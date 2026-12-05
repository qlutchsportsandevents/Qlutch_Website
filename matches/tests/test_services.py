"""The match services against a real Postgres database."""

import uuid
from dataclasses import replace

import pytest

from core.models import AuditLog
from matches import services
from matches.engine_io import build_setup, match_state, stored_events
from matches.models import Ball, BallEditLog, Innings, Match
from scoring import (
    BallEvent,
    End,
    Extra,
    ScoringError,
    TieHandling,
    Wicket,
    WicketType,
    replay,
)
from scoring import errors as E
from stats.models import InningsSummary, PlayerMatchStats, TeamStanding

from .factories import Scorer, make_match, make_team, register, start

pytestmark = pytest.mark.django_db


@pytest.fixture
def match(league):
    tournament, group, teams = league
    m = make_match(teams[0], teams[1], tournament=tournament, group=group, number=1)
    return start(m, teams[0][0])


def summary(state):
    """Comparable figures for every innings of a state."""
    return [
        (i.number, i.batting_team, i.runs, i.wickets, i.legal_balls, i.complete)
        for i in state.innings
    ]


def play_a_win_for_b(scorer: Scorer) -> None:
    scorer.six()
    scorer.dots(5)  # Avengers 6/0
    scorer.four()
    scorer.four()  # Blasters 8/0 after 2 balls


class TestFullMatch:
    def test_result_innings_and_display_fields(self, match, league):
        teams = league[2]
        play_a_win_for_b(Scorer(match))
        match.refresh_from_db()
        assert match.status == Match.Status.COMPLETED
        assert match.result_type == Match.ResultType.WIN
        assert match.winner_id == teams[1][0].pk
        assert match.result_text == "Blasters won by 2 wickets (4 balls left)"

        first, second = Innings.objects.filter(match=match).order_by("number")
        assert (first.batting_team_id, first.is_complete, first.end_reason) == (
            teams[0][0].pk,
            True,
            "overs_complete",
        )
        assert second.target == 7
        assert (second.summary.runs, second.summary.legal_balls) == (8, 2)
        assert first.summary.overs[0]["marks"] == ["6", "0", "0", "0", "0", "0"]

        balls = list(match.balls.order_by("seq"))
        assert [(b.innings_number, b.over_number, b.ball_in_over, b.mark) for b in balls[5:7]] == [
            (1, 1, 6, "0"),
            (2, 1, 1, "4"),
        ]

    def test_player_stats_and_standings(self, match, league):
        _, group, teams = league
        play_a_win_for_b(Scorer(match))
        opener = teams[0][1][0]
        stats = PlayerMatchStats.objects.get(match=match, player=opener)
        assert (stats.runs, stats.balls, stats.sixes, stats.batting_position) == (6, 6, 1, 1)
        assert stats.dismissal_text == "not out"
        assert stats.tournament_id == match.tournament_id
        assert PlayerMatchStats.objects.filter(match=match).count() == 6

        table = list(TeamStanding.objects.filter(group=group).order_by("position"))
        assert [(r.team_id, r.played, r.points) for r in table] == [
            (teams[1][0].pk, 1, 2),
            (teams[2][0].pk, 0, 0),
            (teams[0][0].pk, 1, 0),
        ]
        # Blasters: 8 off 2 balls = 24/over; conceded 6 off 6 = 6/over.
        assert str(table[0].nrr) == "18.000"

    def test_innings_break_status(self, match):
        Scorer(match).dots(6)
        match.refresh_from_db()
        assert match.status == Match.Status.INNINGS_BREAK

    def test_version_bumps_on_every_change(self, match):
        before = match.version
        Scorer(match).ball(1)
        match.refresh_from_db()
        assert match.version == before + 1


class TestRecordBall:
    def test_a_retried_ball_is_stored_once(self, match):
        scorer = Scorer(match)
        ev = scorer.event(runs=2)
        ball_id = uuid.uuid4()
        first = scorer.push(ev, ball_id)
        again = services.record_ball(match, ev, ball_id=ball_id, expected_seq=0)
        assert first.created
        assert not again.created
        assert again.ball.pk == first.ball.pk
        assert match.balls.count() == 1
        assert again.state.current.runs == 2

    def test_stale_seq_is_rejected(self, match):
        scorer = Scorer(match)
        scorer.ball(1)
        with pytest.raises(services.SeqConflict) as exc:
            services.record_ball(match, scorer.event(), ball_id=uuid.uuid4(), expected_seq=0)
        assert (exc.value.expected, exc.value.actual, exc.value.code) == (0, 1, "seq_conflict")
        assert match.balls.count() == 1

    def test_ball_id_from_another_match_is_refused(self, match, league):
        tournament, group, teams = league
        other = start(
            make_match(teams[1], teams[2], tournament=tournament, group=group), teams[1][0]
        )
        taken = Scorer(match).ball(1).ball.pk
        with pytest.raises(services.MatchServiceError) as exc:
            services.record_ball(other, Scorer(other).event(), ball_id=taken, expected_seq=0)
        assert exc.value.code == services.BALL_ID_IN_USE

    def test_engine_rejection_saves_nothing(self, match, league):
        scorer = Scorer(match)
        ev = scorer.event()
        fielder = league[2][1][1][0].pk  # a Blasters player
        bad = replace(
            ev, extra=Extra.WIDE, wicket=scoring_wicket(WicketType.CAUGHT, ev.striker, fielder)
        )
        version = Match.objects.get(pk=match.pk).version
        with pytest.raises(ScoringError) as exc:
            scorer.push(bad)
        assert exc.value.code == E.WICKET_NOT_ALLOWED
        assert match.balls.count() == 0
        assert Match.objects.get(pk=match.pk).version == version

    def test_cannot_score_before_the_toss(self, league):
        tournament, _, teams = league
        m = make_match(teams[0], teams[1], tournament=tournament)
        with pytest.raises(services.MatchServiceError) as exc:
            services.record_ball(m, BallEvent(), ball_id=uuid.uuid4(), expected_seq=0)
        assert exc.value.code == services.NOT_STARTED

    def test_cannot_score_a_closed_match(self, match):
        services.abandon_match(match, by=None)
        with pytest.raises(services.MatchServiceError) as exc:
            Scorer(match).ball(1)
        assert exc.value.code == services.MATCH_CLOSED

    def test_a_ball_with_three_fielders_does_not_fit(self, match, league):
        scorer = Scorer(match)
        ev = scorer.event()
        fielders = tuple(p.pk for p in league[2][1][1])
        ev = replace(ev, wicket=scoring_wicket(WicketType.RUN_OUT, ev.striker, *fielders))
        with pytest.raises(services.MatchServiceError) as exc:
            scorer.push(ev)
        assert exc.value.code == services.BAD_BALL


def scoring_wicket(kind, player_out, *fielders):
    end = End.STRIKER if kind is WicketType.RUN_OUT else None
    return Wicket(kind, player_out, fielders=fielders, end=end)


class TestUndo:
    def test_undo_removes_the_last_ball_and_logs_it(self, match):
        scorer = Scorer(match)
        scorer.ball(1)
        last = scorer.ball(4).ball
        state = services.undo_last_ball(match, by=None, expected_seq=2)
        assert state.current.runs == 1
        assert list(match.balls.values_list("seq", flat=True)) == [0]
        log = BallEditLog.objects.get()
        assert (log.action, log.ball_id, log.before["runs"]) == ("undo", last.pk, 4)

    def test_undo_reopens_a_finished_match_and_its_table(self, match, league):
        group = league[1]
        play_a_win_for_b(Scorer(match))
        services.undo_last_ball(match)
        match.refresh_from_db()
        assert match.status == Match.Status.LIVE
        assert (match.result_type, match.winner_id, match.result_text) == ("", None, "")
        assert not TeamStanding.objects.filter(group=group, played__gt=0).exists()

    def test_nothing_to_undo(self, match):
        with pytest.raises(services.MatchServiceError) as exc:
            services.undo_last_ball(match)
        assert exc.value.code == services.NOTHING_TO_UNDO

    def test_undo_with_a_stale_view_is_refused(self, match):
        scorer = Scorer(match)
        scorer.ball(1)
        scorer.ball(2)
        with pytest.raises(services.SeqConflict):
            services.undo_last_ball(match, expected_seq=1)
        assert match.balls.count() == 2

    def test_cannot_undo_on_an_awarded_match(self, match, league):
        Scorer(match).ball(1)
        services.award_match(match, league[2][0][0].pk, by=None, reason="no-show")
        with pytest.raises(services.MatchServiceError):
            services.undo_last_ball(match)


class TestAdminCorrections:
    """The M2 acceptance test: edit a past ball, and the result equals a fresh replay."""

    def test_edit_ball_7_then_recompute_equals_fresh_replay(self, match):
        scorer = Scorer(match)
        scorer.ball(1)
        scorer.dots(5)  # Avengers 1/0
        scorer.ball(0)  # seq 6: Blasters' first ball
        scorer.ball(1)  # seq 7
        scorer.ball(0)

        ball7 = match.balls.get(seq=7)
        corrected = replace(stored_events(match)[7], runs=6, boundary=True)
        state = services.edit_ball(ball7, corrected, by=None, reason="it was a six")

        expected_events = stored_events(match)
        assert expected_events[7].runs == 6
        fresh = replay(build_setup(match), expected_events)
        assert summary(state) == summary(fresh)
        match.refresh_from_db()
        assert match.status == Match.Status.COMPLETED
        assert match.result_text.startswith("Blasters won")
        ball7.refresh_from_db()
        assert (ball7.edited, ball7.mark) == (True, "6")
        log = BallEditLog.objects.get(action="edit")
        assert (log.before["runs"], log.after["runs"], log.reason) == (1, 6, "it was a six")

    def test_preview_does_not_save(self, match):
        scorer = Scorer(match)
        scorer.ball(1)
        scorer.ball(2)
        ev = replace(stored_events(match)[0], runs=4, boundary=True)
        before, after = services.preview_change(match, replace=(0, ev))
        assert (before.current.runs, after.current.runs) == (3, 6)
        _, after = services.preview_change(match, delete=1)
        assert after.current.runs == 1
        _, after = services.preview_change(match, insert=(0, replace(ev, runs=2, boundary=False)))
        assert after.current.runs == 5
        assert match.balls.get(seq=0).runs == 1

    def test_delete_and_insert_shift_the_log(self, match):
        scorer = Scorer(match)
        for r in (1, 2, 3):
            scorer.ball(r)
        middle = match.balls.get(seq=1)
        services.delete_ball(middle, by=None, reason="duplicate")
        assert list(match.balls.order_by("seq").values_list("runs", flat=True)) == [1, 3]

        missed = replace(stored_events(match)[0], runs=0)
        state = services.insert_ball(match, 0, missed, by=None, reason="missed dot")
        assert list(match.balls.order_by("seq").values_list("runs", flat=True)) == [0, 1, 3]
        assert state.current.legal_balls == 3
        assert BallEditLog.objects.filter(action__in=["delete", "insert"]).count() == 2

    def test_insert_position_must_be_in_range(self, match):
        with pytest.raises(services.MatchServiceError) as exc:
            services.insert_ball(match, 5, BallEvent(), by=None, reason="")
        assert exc.value.code == services.BAD_POSITION

    def test_an_edit_that_breaks_later_balls_is_flagged_not_fatal(self, match, league):
        scorer = Scorer(match)
        scorer.ball(0)
        scorer.ball(1)
        first = match.balls.get(seq=0)
        # Make ball 0 a wicket: ball 1's striker is now out, so replay flags it.
        ev = stored_events(match)[0]
        out = replace(ev, wicket=scoring_wicket(WicketType.BOWLED, ev.striker))
        state = services.edit_ball(first, out, by=None, reason="was bowled")
        assert state.violations
        assert state.violations[0].seq == 1
        assert match_state(match).current.wickets == 1


class TestManualResults:
    def test_abandoned_before_the_toss(self, league):
        tournament, group, teams = league
        m = make_match(teams[0], teams[1], tournament=tournament, group=group)
        services.abandon_match(m, by=None, reason="rain")
        m.refresh_from_db()
        assert (m.status, m.result_type, m.result_text) == ("abandoned", "no_result", "No result")
        row = TeamStanding.objects.get(group=group, team=teams[0][0])
        assert (row.played, row.no_result, row.points) == (1, 1, 1)
        assert AuditLog.objects.filter(action="abandon", note="rain").exists()

    def test_abandoned_mid_match_is_no_result(self, match):
        Scorer(match).ball(4)
        services.abandon_match(match, by=None)
        match.refresh_from_db()
        assert (match.status, match.result_text) == ("abandoned", "No result")

    def test_abandoned_after_a_result_keeps_the_result(self, match):
        play_a_win_for_b(Scorer(match))
        services.abandon_match(match, by=None)
        match.refresh_from_db()
        assert match.result_text.startswith("Blasters won")

    def test_awarded_match_counts_as_a_win_without_nrr(self, match, league):
        group, teams = league[1], league[2]
        Scorer(match).ball(6)
        services.award_match(match, teams[0][0].pk, by=None, reason="Blasters fielded 2")
        match.refresh_from_db()
        assert (match.status, match.result_type) == ("completed", "awarded")
        assert match.result_text == "Avengers awarded the match"
        top = TeamStanding.objects.get(group=group, position=1)
        assert (top.team_id, top.points, top.balls_faced, str(top.nrr)) == (
            teams[0][0].pk,
            2,
            0,
            "0.000",
        )

    def test_bowl_out(self, league):
        tournament, group, teams = league
        tournament.rules.tie_handling = TieHandling.BOWL_OUT
        tournament.rules.save()
        m = start(make_match(teams[0], teams[1], tournament=tournament, group=group), teams[0][0])
        scorer = Scorer(m)
        with pytest.raises(services.MatchServiceError):
            services.set_bowl_out_winner(m, teams[1][0].pk, by=None)
        scorer.ball(2)
        scorer.dots(5)
        scorer.ball(2)
        scorer.dots(5)
        m.refresh_from_db()
        assert (m.status, m.result_text) == ("live", "Match tied; a bowl-out will decide it")
        services.set_bowl_out_winner(m, teams[1][0].pk, by=None)
        m.refresh_from_db()
        assert (m.status, m.decided_by, m.result_text) == (
            "completed",
            "bowl_out",
            "Blasters won the bowl-out",
        )
        assert TeamStanding.objects.get(group=group, team=teams[1][0]).points == 2

    def test_bowl_out_before_the_toss_is_refused(self, league):
        tournament, _, teams = league
        m = make_match(teams[0], teams[1], tournament=tournament)
        with pytest.raises(services.MatchServiceError) as exc:
            services.set_bowl_out_winner(m, teams[0][0].pk, by=None)
        assert exc.value.code == services.NO_BOWL_OUT

    def test_team_must_be_in_the_match(self, match, league):
        with pytest.raises(services.MatchServiceError) as exc:
            services.award_match(match, league[2][2][0].pk, by=None, reason="")
        assert exc.value.code == services.NOT_IN_MATCH


class TestSquadsAndToss:
    def test_login_required(self, league):
        tournament, _, teams = league
        team, squad = teams[0]
        squad[1].user = None
        squad[1].save()
        m = Match.objects.create(team_a=team, team_b=teams[1][0], tournament=tournament)
        with pytest.raises(services.MatchServiceError) as exc:
            services.select_squad(m, team.pk, [p.pk for p in squad])
        assert exc.value.code == services.LOGIN_REQUIRED

    def test_must_be_in_the_registered_squad(self, league):
        tournament, _, teams = league
        m = Match.objects.create(team_a=teams[0][0], team_b=teams[1][0], tournament=tournament)
        outsider = teams[2][1][0]
        with pytest.raises(services.MatchServiceError) as exc:
            services.select_squad(m, teams[0][0].pk, [teams[0][1][0].pk, outsider.pk])
        assert exc.value.code == services.NOT_REGISTERED

    def test_friendlies_need_no_registration(self, db):
        a, b = make_team("Ants", 2), make_team("Bees", 2)
        m = start(make_match(a, b), a[0])
        assert m.status == Match.Status.LIVE
        assert m.rules_snapshot["players_per_side"] == 7

    @pytest.mark.parametrize(
        ("playing", "bench", "code"),
        [
            (1, 0, services.BAD_SQUAD_SIZE),
            (4, 0, services.BAD_SQUAD_SIZE),
            ("dup", 0, services.BAD_SQUAD_SIZE),
            ("ghost", 0, services.UNKNOWN_PLAYER),
        ],
    )
    def test_squad_validation(self, league, playing, bench, code):
        tournament, _, teams = league
        team, squad = teams[0]
        m = Match.objects.create(team_a=team, team_b=teams[1][0], tournament=tournament)
        ids = [p.pk for p in squad]
        picks = {
            1: ids[:1],
            4: [*ids, teams[2][1][0].pk],
            "dup": [ids[0], ids[0]],
            "ghost": [ids[0], 999_999],
        }[playing]
        with pytest.raises(services.MatchServiceError) as exc:
            services.select_squad(m, team.pk, picks)
        assert exc.value.code == code

    def test_bench_captain_and_keeper(self, league):
        tournament, _, teams = league
        team, squad = make_team("Deep", 4)
        register(tournament, team, squad)
        m = Match.objects.create(team_a=team, team_b=teams[1][0], tournament=tournament)
        rows = services.select_squad(
            m,
            team.pk,
            [p.pk for p in squad[:3]],
            bench=[squad[3].pk],
            captain=squad[0].pk,
            keeper=squad[2].pk,
        )
        assert [(r.batting_order, r.is_playing) for r in rows] == [
            (1, True),
            (2, True),
            (3, True),
            (None, False),
        ]
        assert rows[0].is_captain
        assert rows[2].is_keeper

    def test_squads_lock_at_the_toss(self, match, league):
        team, squad = league[2][0]
        with pytest.raises(services.MatchServiceError) as exc:
            services.select_squad(match, team.pk, [p.pk for p in squad])
        assert exc.value.code == services.SQUAD_LOCKED

    def test_rules_are_frozen_at_the_toss(self, match, league):
        tournament = league[0]
        tournament.rules.overs_per_innings = 10
        tournament.rules.save()
        match.refresh_from_db()
        assert match.rules_snapshot["overs_per_innings"] == 1
        assert match_state(match).current.max_legal_balls == 6
        assert AuditLog.objects.filter(action="toss", object_id=str(match.pk)).exists()

    def test_per_match_override(self, league):
        tournament, _, teams = league
        m = make_match(
            teams[0], teams[1], tournament=tournament, rules_override={"overs_per_innings": 2}
        )
        start(m, teams[1][0])
        assert m.rules_snapshot["overs_per_innings"] == 2
        assert m.batting_first == teams[1][0]

    def test_bad_override_is_reported(self, league):
        tournament, _, teams = league
        m = make_match(teams[0], teams[1], tournament=tournament)
        m.rules_override = {"overs_per_innings": 0}
        m.save()
        with pytest.raises(services.MatchServiceError) as exc:
            start(m, teams[0][0])
        assert exc.value.code == services.BAD_RULES

    def test_toss_checks(self, league):
        tournament, _, teams = league
        m = Match.objects.create(team_a=teams[0][0], tournament=tournament)
        with pytest.raises(services.MatchServiceError, match="Both teams"):
            services.start_match(m, toss_winner_id=teams[0][0].pk, decision="bat")
        m.team_b = teams[1][0]
        m.save()
        with pytest.raises(services.MatchServiceError) as exc:
            services.start_match(m, toss_winner_id=teams[0][0].pk, decision="bat")
        assert exc.value.code == services.SQUAD_MISSING
        with pytest.raises(services.MatchServiceError) as exc:
            services.start_match(m, toss_winner_id=teams[0][0].pk, decision="field")
        assert exc.value.code == services.BAD_RULES

    def test_toss_only_once(self, match, league):
        with pytest.raises(services.MatchServiceError) as exc:
            services.start_match(match, toss_winner_id=league[2][0][0].pk, decision="bowl")
        assert exc.value.code == services.ALREADY_STARTED

    def test_bowl_first(self, league):
        tournament, _, teams = league
        m = start(make_match(teams[0], teams[1], tournament=tournament), teams[0][0])
        m.toss_decision = Match.TossDecision.BOWL
        assert m.batting_first == teams[1][0]


def test_innings_summary_rows_are_replaced_not_duplicated(match):
    scorer = Scorer(match)
    scorer.ball(1)
    scorer.ball(2)
    assert InningsSummary.objects.filter(innings__match=match).count() == 1
    assert Ball.objects.filter(match=match).count() == 2
