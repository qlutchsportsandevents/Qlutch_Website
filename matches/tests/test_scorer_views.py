"""The scorer screens, through the Django test client."""

import uuid

import pytest
from django.urls import reverse

from matches.models import Ball, Match, ScorerAssignment
from matches.scorer import BallForm, build_screen, resolve_crease
from scoring import EventKind, Extra, PenaltyTo, WicketType, next_ball
from tournaments.models import TournamentScorer

from .factories import Scorer, make_match, make_tournament, make_user, start

pytestmark = pytest.mark.django_db


@pytest.fixture
def scorer():
    return make_user("scorer@example.com")


@pytest.fixture
def fixture_match(league, scorer):
    tournament, group, teams = league
    m = Match.objects.create(
        team_a=teams[0][0], team_b=teams[1][0], tournament=tournament, group=group, number=1
    )
    ScorerAssignment.objects.create(match=m, user=scorer)
    return m


@pytest.fixture
def live(league, scorer):
    """Started match (Avengers bat), plus the two XIs."""
    tournament, group, teams = league
    m = make_match(teams[0], teams[1], tournament=tournament, group=group, number=1)
    ScorerAssignment.objects.create(match=m, user=scorer)
    return start(m, teams[0][0]), teams[0][1], teams[1][1]


@pytest.fixture
def client_as(client, scorer):
    client.force_login(scorer)
    return client


def url(name, match):
    return reverse(f"scorer:{name}", args=[match.pk])


def post_ball(client, match, **fields):
    match.refresh_from_db()
    nb = next_ball(build_screen(match).state)
    data = {
        "ball_id": str(uuid.uuid4()),
        "expected_seq": match.balls.count(),
        "striker": nb.striker,
        "non_striker": nb.non_striker,
        "bowler": nb.bowler,
        "runs": "0",
    }
    data.update(fields)
    return client.post(url("ball", match), {k: v for k, v in data.items() if v is not None})


class TestAccess:
    def test_anonymous_is_sent_to_sign_in(self, client, fixture_match):
        response = client.get(url("screen", fixture_match))
        assert response.status_code == 302
        assert reverse("login") in response["Location"]

    def test_someone_else_is_forbidden(self, client, fixture_match):
        client.force_login(make_user())
        assert client.get(url("screen", fixture_match)).status_code == 403
        assert client.post(url("undo", fixture_match)).status_code == 403

    def test_assigned_scorer_and_staff_can_score(self, client, client_as, fixture_match):
        assert client_as.get(url("screen", fixture_match)).status_code == 200
        client.force_login(make_user(is_staff=True))
        assert client.get(url("screen", fixture_match)).status_code == 200

    def test_my_matches_lists_only_assigned_matches(self, client_as, fixture_match, league):
        tournament, _, teams = league
        Match.objects.create(team_a=teams[1][0], team_b=teams[2][0], tournament=tournament)
        response = client_as.get(reverse("scorer:matches"))
        assert list(response.context["live"]) == [fixture_match]

    def test_staff_see_every_match(self, client, fixture_match, league):
        tournament, _, teams = league
        Match.objects.create(team_a=teams[1][0], team_b=teams[2][0], tournament=tournament)
        client.force_login(make_user(is_staff=True))
        assert len(client.get(reverse("scorer:matches")).context["live"]) == 2

    def test_tournament_scorer_scores_every_match_in_it(self, client, league):
        tournament, group, teams = league
        first = Match.objects.create(
            team_a=teams[0][0], team_b=teams[1][0], tournament=tournament, group=group, number=1
        )
        other = make_tournament("Another Cup")
        elsewhere = Match.objects.create(team_a=teams[0][0], team_b=teams[1][0], tournament=other)
        user = make_user()
        scorer = TournamentScorer.objects.create(tournament=tournament, user=user)
        client.force_login(user)
        # A match made after the role was given is covered too.
        later = Match.objects.create(
            team_a=teams[1][0], team_b=teams[2][0], tournament=tournament, number=2
        )
        ScorerAssignment.objects.create(match=later, user=user)  # both ways: listed once
        assert client.get(url("screen", first)).status_code == 200
        assert client.get(url("screen", later)).status_code == 200
        assert client.get(url("screen", elsewhere)).status_code == 403
        live = client.get(reverse("scorer:matches")).context["live"]
        assert sorted(m.pk for m in live) == [first.pk, later.pk]

        scorer.active = False
        scorer.save()
        assert client.get(url("screen", first)).status_code == 403
        assert client.get(url("screen", later)).status_code == 200

    def test_get_only_and_post_only(self, client_as, fixture_match):
        assert client_as.post(url("screen", fixture_match)).status_code == 405
        assert client_as.get(url("ball", fixture_match)).status_code == 405


class TestBeforeTheMatch:
    def test_squads_then_toss(self, client_as, fixture_match, league):
        teams = league[2]
        response = client_as.get(url("screen", fixture_match))
        s = response.context["s"]
        assert s.stage == "squads"
        assert s.extra["team"] == teams[0][0]
        assert s.extra["picked"] == {p.pk for p in teams[0][1]}  # all three pre-ticked

        for team, squad in teams[:2]:
            response = client_as.post(
                url("squad", fixture_match),
                {"team": team.pk, "players": [p.pk for p in squad]},
            )
        assert response.context["s"].stage == "toss"

        response = client_as.post(
            url("toss", fixture_match), {"winner": teams[1][0].pk, "decision": "bowl"}
        )
        s = response.context["s"]
        assert (s.stage, s.pick.role) == ("pick", "striker")
        assert s.message == "Toss recorded. Play!"
        fixture_match.refresh_from_db()
        assert fixture_match.batting_first == teams[0][0]

    def test_squad_errors_are_shown(self, client_as, fixture_match, league):
        team, squad = league[2][0]
        response = client_as.post(
            url("squad", fixture_match), {"team": team.pk, "players": [squad[0].pk]}
        )
        assert "between 2 and 3" in response.context["s"].error
        response = client_as.post(url("squad", fixture_match), {"team": "x"})
        assert response.context["s"].error

    def test_edit_a_squad_from_the_toss_step(self, client_as, live):
        match = Match.objects.create(team_a=live[0].team_a, team_b=live[0].team_b)
        ScorerAssignment.objects.create(match=match, user=live[0].scorers.first().user)
        for team, squad in ((match.team_a, live[1]), (match.team_b, live[2])):
            client_as.post(url("squad", match), {"team": team.pk, "players": [p.pk for p in squad]})
        s = client_as.get(url("screen", match), {"edit_squad": match.team_b_id}).context["s"]
        assert (s.stage, s.extra["team"]) == ("squads", match.team_b)

    def test_toss_errors_are_shown(self, client_as, fixture_match):
        assert client_as.post(url("toss", fixture_match), {}).context["s"].error
        response = client_as.post(url("toss", fixture_match), {"winner": 1, "decision": "bat"})
        assert response.context["s"].error


class TestScoring:
    def test_pick_openers_and_bowler_then_pad(self, client_as, live):
        match, bat, bowl = live
        s = client_as.get(url("screen", match)).context["s"]
        assert s.pick.role == "striker"
        assert [pid for pid, _ in s.pick_options] == [p.pk for p in bat]
        s = client_as.get(url("screen", match), {"striker": bat[1].pk}).context["s"]
        assert s.pick.role == "non_striker"
        assert bat[1].pk not in s.pick.options
        params = {"striker": bat[1].pk, "non_striker": bat[0].pk}
        s = client_as.get(url("screen", match), params).context["s"]
        assert s.pick.role == "bowler"
        s = client_as.get(url("screen", match), params | {"bowler": bowl[2].pk}).context["s"]
        assert s.stage == "pad"
        assert (s.crease.striker, s.crease.non_striker, s.crease.bowler) == (
            bat[1].pk,
            bat[0].pk,
            bowl[2].pk,
        )

    def test_a_boundary_four(self, client_as, live):
        match, bat, bowl = live
        response = post_ball(
            client_as, match, striker=bat[0].pk, non_striker=bat[1].pk, bowler=bowl[0].pk, runs="4b"
        )
        ball = Ball.objects.get(match=match)
        assert (ball.runs, ball.is_boundary, ball.mark) == (4, True, "4")
        s = response.context["s"]
        assert s.stage == "pad"
        assert [c.tone for c in s.over_cells] == ["boundary"] + ["empty"] * 5
        assert s.over_cells[0].newest

    def test_htmx_gets_just_the_panel(self, client_as, live):
        match = live[0]
        response = client_as.get(url("screen", match), headers={"HX-Request": "true"})
        assert b"<html" not in response.content
        assert b'id="scorer"' not in response.content

    def test_innings_end_needs_confirming(self, client_as, live):
        match, bat, bowl = live
        post_ball(client_as, match, striker=bat[0].pk, non_striker=bat[1].pk, bowler=bowl[0].pk)
        for _ in range(4):
            post_ball(client_as, match)
        response = post_ball(client_as, match, runs="1")
        s = response.context["s"]
        assert s.stage == "confirm"
        assert s.extra["ends"] == "innings"
        assert match.balls.count() == 5  # not saved yet

        response = client_as.post(url("ball", match), dict(s.extra["post"]) | {"confirm": "1"})
        s = response.context["s"]
        assert match.balls.count() == 6
        assert (s.stage, s.pick.role, s.extra["innings_break"]) == ("pick", "striker", True)
        assert s.score["target"] == 2

    def test_match_end_needs_confirming_then_shows_the_result(self, client_as, live):
        match, bat, bowl = live
        post_ball(client_as, match, striker=bat[0].pk, non_striker=bat[1].pk, bowler=bowl[0].pk)
        for _ in range(5):
            post_ball(client_as, match, confirm="1")
        post_ball(
            client_as, match, striker=bowl[0].pk, non_striker=bowl[1].pk, bowler=bat[0].pk, runs="0"
        )
        response = post_ball(client_as, match, runs="1")
        assert response.context["s"].extra["ends"] == "match"
        response = post_ball(client_as, match, runs="1", confirm="1")
        s = response.context["s"]
        assert s.stage == "result"
        assert s.result["text"] == "Blasters won by 2 wickets (4 balls left)"
        assert [i["score"] for i in s.result["innings"]] == ["0/0", "1/0"]

    def test_engine_errors_are_friendly(self, client_as, live):
        match, bat, bowl = live
        post_ball(client_as, match, striker=bat[0].pk, non_striker=bat[1].pk, bowler=bowl[0].pk)
        response = post_ball(client_as, match, bowler=bowl[1].pk)  # mid-over change
        s = response.context["s"]
        assert (
            s.error
            == f"{bowl[1].display_name} can't take over mid-over unless the bowler is injured."
        )
        assert match.balls.count() == 1

    def test_a_stale_screen_is_refreshed(self, client_as, live):
        match, bat, bowl = live
        post_ball(client_as, match, striker=bat[0].pk, non_striker=bat[1].pk, bowler=bowl[0].pk)
        response = post_ball(client_as, match, expected_seq=0, confirm="1")
        assert "Someone else scored" in response.context["s"].error
        assert match.balls.count() == 1

    def test_a_double_tap_is_stored_once(self, client_as, live):
        match, bat, bowl = live
        same = str(uuid.uuid4())
        for _ in range(2):
            post_ball(
                client_as,
                match,
                ball_id=same,
                expected_seq=0,
                striker=bat[0].pk,
                non_striker=bat[1].pk,
                bowler=bowl[0].pk,
                runs="1",
                confirm="1",
            )
        assert match.balls.count() == 1

    def test_garbage_input_is_rejected_kindly(self, client_as, live):
        match = live[0]
        response = client_as.post(url("ball", match), {"runs": "9"})
        assert response.context["s"].error == "That tap didn't register. Try again."

    def test_undo(self, client_as, live):
        match, bat, bowl = live
        post_ball(
            client_as, match, striker=bat[0].pk, non_striker=bat[1].pk, bowler=bowl[0].pk, runs="6b"
        )
        response = client_as.post(url("undo", match), {"expected_seq": 1})
        assert match.balls.count() == 0
        assert response.context["s"].message == "Undone: 6"
        response = client_as.post(url("undo", match), {"expected_seq": "x"})
        assert response.context["s"].error == "There is nothing to undo."

    def test_a_tie_goes_to_a_super_over(self, client_as, live):
        match, bat, bowl = live
        post_ball(client_as, match, striker=bat[0].pk, non_striker=bat[1].pk, bowler=bowl[0].pk)
        for _ in range(5):
            post_ball(client_as, match, confirm="1")
        post_ball(client_as, match, striker=bowl[0].pk, non_striker=bowl[1].pk, bowler=bat[0].pk)
        for _ in range(4):
            post_ball(client_as, match)
        response = post_ball(client_as, match, confirm="1")  # 0 v 0: a tie
        s = response.context["s"]
        assert (s.stage, s.pick.role, s.inn.is_super_over) == ("pick", "striker", True)
        assert "Super over" in response.content.decode()

        # Blasters (who batted second) bat first in the super over and hit a six.
        post_ball(
            client_as,
            match,
            striker=bowl[0].pk,
            non_striker=bowl[1].pk,
            bowler=bat[0].pk,
            runs="6b",
        )
        for _ in range(5):
            post_ball(client_as, match, confirm="1")
        s = post_ball(
            client_as, match, striker=bat[0].pk, non_striker=bat[1].pk, bowler=bowl[0].pk
        ).context["s"]
        assert s.score["target"] == 7
        for _ in range(4):
            post_ball(client_as, match)
        s = post_ball(client_as, match, confirm="1").context["s"]
        assert s.stage == "result"
        assert s.result["text"] == "Blasters won the super over"
        assert [i["super_over"] for i in s.result["innings"]] == [False, False, True, True]

    def test_bowl_out(self, client_as, league, scorer):
        tournament, group, teams = league
        tournament.rules.tie_handling = "bowl_out"
        tournament.rules.save()
        m = start(make_match(teams[0], teams[1], tournament=tournament, group=group), teams[0][0])
        ScorerAssignment.objects.create(match=m, user=scorer)
        bat, bowl = teams[0][1], teams[1][1]
        post_ball(
            client_as, m, striker=bat[0].pk, non_striker=bat[1].pk, bowler=bowl[0].pk, confirm="1"
        )
        for _ in range(5):
            post_ball(client_as, m, confirm="1")
        post_ball(
            client_as, m, striker=bowl[0].pk, non_striker=bowl[1].pk, bowler=bat[0].pk, confirm="1"
        )
        for _ in range(4):
            post_ball(client_as, m, confirm="1")
        s = post_ball(client_as, m, confirm="1").context["s"]
        assert (s.stage, s.result["awaiting_bowl_out"]) == ("result", True)
        assert client_as.post(url("bowl_out", m), {"winner": "x"}).context["s"].error
        s = client_as.post(url("bowl_out", m), {"winner": teams[1][0].pk}).context["s"]
        assert s.result["text"] == "Blasters won the bowl-out"


class TestBallForm:
    """How a tap (plus the extras chips) becomes an engine event."""

    def event(self, **fields):
        form = BallForm(
            {
                "ball_id": str(uuid.uuid4()),
                "expected_seq": 0,
                "striker": 1,
                "non_striker": 2,
                "bowler": 3,
            }
            | fields
        )
        assert form.is_valid(), form.errors
        return form.to_event()

    @pytest.mark.parametrize(
        ("fields", "expected"),
        [
            ({"runs": "2"}, {"runs": 2, "extra": Extra.NONE}),
            ({"runs": "4"}, {"runs": 4, "boundary": False}),
            ({"runs": "6b"}, {"runs": 6, "boundary": True}),
            ({"delivery": "wide", "runs": "0"}, {"extra": Extra.WIDE, "extra_runs": 0}),
            (
                {"delivery": "wide", "runs": "4b"},
                {"extra": Extra.WIDE, "extra_runs": 4, "boundary": True},
            ),
            ({"delivery": "no_ball", "runs": "6b"}, {"extra": Extra.NO_BALL, "runs": 6}),
            (
                {"delivery": "no_ball", "runs_as": "leg_bye", "runs": "1"},
                {
                    "extra": Extra.NO_BALL,
                    "extra_runs": 1,
                    "no_ball_extra": Extra.LEG_BYE,
                    "runs": 0,
                },
            ),
            ({"runs_as": "bye", "runs": "3"}, {"extra": Extra.BYE, "extra_runs": 3}),
            ({"runs_as": "leg_bye", "runs": "4b"}, {"extra": Extra.LEG_BYE, "extra_runs": 4}),
        ],
    )
    def test_runs_and_extras(self, fields, expected):
        ev = self.event(**fields)
        for key, value in expected.items():
            assert getattr(ev, key) == value

    def test_wicket_fields_count_only_with_the_out_button(self):
        assert self.event(wicket_type="bowled", runs="1").wicket is None
        ev = self.event(wicket_type="caught", fielder=9, action="wicket", runs="4b")
        assert (ev.wicket.kind, ev.wicket.player_out, ev.wicket.fielders) == (
            WicketType.CAUGHT,
            1,
            (9,),
        )
        assert (ev.runs, ev.boundary) == (0, False)

    def test_run_out_of_the_non_striker_with_a_run(self):
        ev = self.event(
            action="wicket",
            wicket_type="run_out",
            out_end="non_striker",
            wicket_runs=1,
            fielder=9,
            second_fielder=8,
        )
        w = ev.wicket
        assert (w.player_out, w.end.value, w.fielders, ev.runs) == (2, "non_striker", (9, 8), 1)

    def test_retirement_and_penalty(self):
        ev = self.event(action="retire", retire_who="non_striker", retire_type="retired_out")
        assert (ev.kind, ev.wicket.kind, ev.wicket.player_out) == (
            EventKind.RETIREMENT,
            WicketType.RETIRED_OUT,
            2,
        )
        ev = self.event(action="penalty", penalty_to="fielding")
        assert (ev.kind, ev.penalty_runs, ev.penalty_to) == (
            EventKind.PENALTY,
            5,
            PenaltyTo.FIELDING,
        )

    def test_bad_runs(self):
        form = BallForm({"ball_id": str(uuid.uuid4()), "expected_seq": 0, "runs": "8"})
        assert not form.is_valid()


class TestCrease:
    def test_swap_strike_and_change_bowler(self, live):
        match, _, bowl = live

        Scorer(match).ball(0)
        state = build_screen(match).state
        nb = next_ball(state)
        crease, pick = resolve_crease(state, {"striker": nb.non_striker, "non_striker": nb.striker})
        assert pick is None
        assert (crease.striker, crease.non_striker) == (nb.non_striker, nb.striker)

        _, pick = resolve_crease(state, {"change_bowler": "1"})
        assert pick.replacing
        assert nb.bowler not in pick.options
        crease, pick = resolve_crease(state, {"bowler": bowl[1].pk, "bowler_replaced": "1"})
        assert (pick, crease.bowler, crease.bowler_replaced) == (None, bowl[1].pk, True)
