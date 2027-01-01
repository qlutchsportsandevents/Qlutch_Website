"""Registrations, fixture generation, fixture edits, scorers, and knockout placeholders."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import pairwise

import pytest

from matches import services as match_services
from matches.models import Match, MatchSquad, ScorerAssignment
from matches.tests.factories import Scorer, make_team, make_tournament, make_user
from scoring.fixtures import Slot, SlotKind
from tournaments import services as ts
from tournaments.models import Registration, Stage, Tournament

pytestmark = pytest.mark.django_db

KICK_OFF = datetime(2026, 12, 20, 18, 0, tzinfo=UTC)


@pytest.fixture
def staff():
    return make_user("staff@example.com", is_staff=True)


def entered(tournament, n, *, by, players=3):
    """n approved teams, entered in order (that is their default seeding)."""
    teams = []
    for i in range(n):
        team, _ = make_team(f"Team {chr(65 + i)}", players=players)
        reg = ts.add_registration(tournament, team, by=by)
        ts.set_registration_status(reg, Registration.Status.APPROVED, by=by)
        teams.append(team)
    return teams


def cup(fmt=Tournament.Format.ROUND_ROBIN):
    t = make_tournament(overs_per_innings=1, players_per_side=3)
    t.format = fmt
    t.venue = "Cage 1"
    t.save()
    return t


def play(match, winner):
    """Finish a match: the winner bats first, hits a six, then defends with dots."""
    match.refresh_from_db()
    for team in (match.team_a, match.team_b):
        squad = Registration.objects.get(tournament=match.tournament, team=team).squad.all()
        match_services.select_squad(match, team.pk, [p.pk for p in squad])
    match_services.start_match(match, toss_winner_id=winner.pk, decision="bat")
    match.refresh_from_db()
    s = Scorer(match)
    s.six()
    while not s.state.finished:
        s.ball(0)
    match.refresh_from_db()
    assert match.winner_id == winner.pk


class TestRegistrations:
    def test_entering_a_team_takes_its_current_players(self, staff):
        t = cup()
        team, squad = make_team("Vipers", players=4)
        reg = ts.add_registration(t, team, by=staff)
        assert reg.status == Registration.Status.PENDING
        assert set(reg.squad.all()) == set(squad)
        with pytest.raises(ts.TournamentServiceError) as e:
            ts.add_registration(t, team, by=staff)
        assert e.value.code == ts.ALREADY_REGISTERED

    def test_max_teams(self, staff):
        t = cup()
        t.max_teams = 2
        t.save()
        entered(t, 2, by=staff)
        team, _ = make_team("Late")
        reg = ts.add_registration(t, team, by=staff)
        with pytest.raises(ts.TournamentServiceError) as e:
            ts.set_registration_status(reg, Registration.Status.APPROVED, by=staff)
        assert e.value.code == ts.TOURNAMENT_FULL
        ts.set_registration_status(reg, Registration.Status.REJECTED, by=staff)

    def test_mark_paid_and_back(self, staff):
        t = cup()
        team, _ = make_team("Vipers")
        reg = ts.add_registration(t, team, by=staff)
        reg = ts.set_payment(reg, Registration.Payment.PAID, by=staff)
        assert (reg.paid_marked_by, reg.paid_at is not None) == (staff, True)
        reg = ts.set_payment(reg, Registration.Payment.UNPAID, by=staff)
        assert (reg.paid_marked_by, reg.paid_at) == (None, None)
        with pytest.raises(ValueError, match="bitcoin"):
            ts.set_payment(reg, "bitcoin", by=staff)
        with pytest.raises(ValueError, match="maybe"):
            ts.set_registration_status(reg, "maybe", by=staff)

    def test_squad_is_a_subset_of_the_team(self, staff):
        t = cup()
        team, squad = make_team("Vipers", players=4)
        _, others = make_team("Others", players=1)
        reg = ts.add_registration(t, team, by=staff)
        ts.set_squad(reg, [squad[0].pk, squad[1].pk], by=staff)
        assert reg.squad.count() == 2
        for bad in ([], [others[0].pk]):
            with pytest.raises(ts.TournamentServiceError):
                ts.set_squad(reg, bad, by=staff)


class TestGeneration:
    def test_round_robin_with_play_offs(self, staff):
        t = cup()
        teams = entered(t, 4, by=staff)
        plan = ts.FixturePlan(qualifiers=4, first_match_at=KICK_OFF, minutes_between=30)
        matches = ts.generate_fixtures(t, plan, by=staff)
        league = [m for m in matches if not m.code]
        assert len(league) == 6
        assert {frozenset((m.team_a_id, m.team_b_id)) for m in league} == {
            frozenset((a.pk, b.pk)) for i, a in enumerate(teams) for b in teams[i + 1 :]
        }
        ko = {m.code: (m.team_a_source, m.team_b_source) for m in matches if m.code}
        assert ko == {
            "SF1": ("League #1", "League #4"),
            "SF2": ("League #2", "League #3"),
            "F": ("Winner SF1", "Winner SF2"),
        }
        assert [m.number for m in matches] == list(range(1, 10))
        assert matches[1].scheduled_at - matches[0].scheduled_at == timedelta(minutes=30)
        assert {m.venue for m in matches} == {"Cage 1"}
        assert [s.kind for s in t.stages.all()] == ["league", "semi_final", "final"]

    def test_groups_then_knockouts(self, staff):
        t = cup(Tournament.Format.GROUPS_KNOCKOUT)
        teams = entered(t, 8, by=staff)
        matches = ts.generate_fixtures(
            t, ts.FixturePlan(groups=2, qualifiers=2, third_place=True), by=staff
        )
        groups = {
            g.name: [x.team_id for x in g.groupteam_set.all()]
            for g in t.stages.first().groups.all()
        }
        ids = [x.pk for x in teams]
        assert groups == {
            "A": [ids[0], ids[3], ids[4], ids[7]],
            "B": [ids[1], ids[2], ids[5], ids[6]],
        }
        assert len([m for m in matches if m.group_id]) == 12
        # Two groups interleaved: nobody plays twice in a row.
        league = [(m.team_a_id, m.team_b_id) for m in matches if m.group_id]
        assert all(not set(x) & set(y) for x, y in pairwise(league))
        ko = {m.code: (m.team_a_source, m.team_b_source) for m in matches if m.code}
        assert ko["SF1"] == ("A1", "B2")
        assert ko["SF2"] == ("B1", "A2")
        assert ko["3P"] == ("Loser SF1", "Loser SF2")

    def test_straight_knockout_is_seeded(self, staff):
        t = cup(Tournament.Format.KNOCKOUT)
        teams = entered(t, 4, by=staff)
        seeding = [teams[2].pk, teams[0].pk, teams[3].pk, teams[1].pk]
        matches = ts.generate_fixtures(t, ts.FixturePlan(seeding=seeding), by=staff)
        sf1, sf2, final = matches
        assert (sf1.team_a_id, sf1.team_b_id) == (teams[2].pk, teams[1].pk)
        assert (sf2.team_a_id, sf2.team_b_id) == (teams[0].pk, teams[3].pk)
        assert (final.team_a_id, final.team_a_source) == (None, "Winner SF1")

    @pytest.mark.parametrize(
        ("fmt", "n", "plan"),
        [
            (Tournament.Format.ROUND_ROBIN, 3, ts.FixturePlan(qualifiers=4)),
            (Tournament.Format.ROUND_ROBIN, 4, ts.FixturePlan(qualifiers=3)),
            (Tournament.Format.GROUPS_KNOCKOUT, 8, ts.FixturePlan(groups=3, qualifiers=2)),
            (Tournament.Format.GROUPS_KNOCKOUT, 3, ts.FixturePlan(groups=2, qualifiers=1)),
            (Tournament.Format.KNOCKOUT, 33, ts.FixturePlan()),
        ],
    )
    def test_impossible_plans_are_refused(self, staff, fmt, n, plan):
        t = cup(fmt)
        entered(t, n, by=staff)
        with pytest.raises(ts.TournamentServiceError):
            ts.generate_fixtures(t, plan, by=staff)
        assert not t.matches.exists()

    def test_needs_two_teams_and_a_full_seeding(self, staff):
        t = cup()
        entered(t, 1, by=staff)
        with pytest.raises(ts.TournamentServiceError) as e:
            ts.generate_fixtures(t, ts.FixturePlan(), by=staff)
        assert e.value.code == ts.NOT_ENOUGH_TEAMS
        teams = entered(t, 1, by=staff)
        with pytest.raises(ts.TournamentServiceError) as e:
            ts.generate_fixtures(t, ts.FixturePlan(seeding=[teams[0].pk]), by=staff)
        assert e.value.code == ts.BAD_TEAMS

    def test_regenerate_until_a_match_starts(self, staff):
        t = cup()
        entered(t, 3, by=staff)
        ts.generate_fixtures(t, ts.FixturePlan(), by=staff)
        first = ts.generate_fixtures(t, ts.FixturePlan(double_round_robin=True), by=staff)
        assert t.matches.count() == 6
        play(first[0], first[0].team_a)
        with pytest.raises(ts.TournamentServiceError) as e:
            ts.generate_fixtures(t, ts.FixturePlan(), by=staff)
        assert e.value.code == ts.FIXTURES_STARTED


class TestPlaceholders:
    @pytest.mark.parametrize(
        "label",
        ["A1", "B2", "League #3", "Winner SF1", "Loser QF4", "Winner F"],
    )
    def test_labels_round_trip(self, label):
        assert ts.parse_slot(label).label == label

    @pytest.mark.parametrize("label", ["", "TBD", "a1", "Winner"])
    def test_unknown_labels(self, label):
        assert ts.parse_slot(label) is None

    def test_league_then_final_fills_and_unfills(self, staff):
        t = cup()
        a, b, c = entered(t, 3, by=staff)
        matches = ts.generate_fixtures(t, ts.FixturePlan(qualifiers=2), by=staff)
        league, final = matches[:3], matches[3]
        # A beats everyone, B beats C: A is 1st, B 2nd.
        wins = {frozenset((a.pk, b.pk)): a, frozenset((a.pk, c.pk)): a, frozenset((b.pk, c.pk)): b}
        for m in league[:-1]:
            play(m, wins[frozenset((m.team_a_id, m.team_b_id))])
            final.refresh_from_db()
            assert (final.team_a_id, final.team_b_id) == (None, None)  # league not finished
        last = league[-1]
        play(last, wins[frozenset((last.team_a_id, last.team_b_id))])
        final.refresh_from_db()
        assert (final.team_a_id, final.team_b_id) == (a.pk, b.pk)
        assert final.team_a_source == "League #1"  # still a placeholder, so it can change

        # The final's squads get picked, then the last league ball is undone.
        reg = Registration.objects.get(tournament=t, team=a)
        match_services.select_squad(final, a.pk, [p.pk for p in reg.squad.all()])
        match_services.undo_last_ball(last, by=staff)
        final.refresh_from_db()
        assert (final.team_a_id, final.team_b_id) == (None, None)
        assert not MatchSquad.objects.filter(match=final).exists()

    def test_semi_winners_and_losers_move_on(self, staff):
        t = cup(Tournament.Format.KNOCKOUT)
        teams = entered(t, 4, by=staff)
        sf1, sf2, final, third = ts.generate_fixtures(t, ts.FixturePlan(third_place=True), by=staff)
        play(sf1, teams[3])  # an upset
        play(sf2, teams[1])
        final.refresh_from_db()
        third.refresh_from_db()
        assert (final.team_a_id, final.team_b_id) == (teams[3].pk, teams[1].pk)
        assert (third.team_a_id, third.team_b_id) == (teams[0].pk, teams[2].pk)

    def test_a_draw_with_byes_plays_through(self, staff):
        t = cup(Tournament.Format.KNOCKOUT)
        teams = entered(t, 6, by=staff)
        assert ts.knockout_byes(t) == 2
        qf1, qf2, sf1, sf2, final = ts.generate_fixtures(t, ts.FixturePlan(), by=staff)
        assert (qf1.team_a_id, qf1.team_b_id) == (teams[3].pk, teams[4].pk)
        # The best two are already in their semi-finals, waiting for an opponent.
        assert (sf1.team_a_id, sf1.team_b_id) == (teams[0].pk, None)
        assert sf1.team_b_source == "Winner QF1"
        play(qf1, teams[4])
        play(qf2, teams[5])
        sf1.refresh_from_db()
        sf2.refresh_from_db()
        assert (sf1.team_b_id, sf2.team_b_id) == (teams[4].pk, teams[5].pk)
        play(sf1, teams[4])
        play(sf2, teams[1])
        final.refresh_from_db()
        assert (final.team_a_id, final.team_b_id) == (teams[4].pk, teams[1].pk)

    def test_group_positions(self, staff):
        t = cup(Tournament.Format.GROUPS_KNOCKOUT)
        entered(t, 4, by=staff)
        matches = ts.generate_fixtures(t, ts.FixturePlan(groups=2, qualifiers=1), by=staff)
        for m in matches[:2]:
            play(m, m.team_b)
        final = matches[-1]
        final.refresh_from_db()
        assert {final.team_a_id, final.team_b_id} == {matches[0].team_b_id, matches[1].team_b_id}
        assert ts.resolve_slot(t, Slot(SlotKind.GROUP_POSITION, position=1, group="Z")) is None


class TestEditing:
    def test_pick_a_team_by_hand_replaces_the_placeholder(self, staff):
        t = cup(Tournament.Format.KNOCKOUT)
        teams = entered(t, 2, by=staff)
        ts.generate_fixtures(t, ts.FixturePlan(), by=staff)
        t2 = cup()
        t2_teams = entered(t2, 3, by=staff)
        matches = ts.generate_fixtures(t2, ts.FixturePlan(qualifiers=2), by=staff)
        final = matches[-1]
        final = ts.update_fixture(
            final,
            team_a=t2_teams[2].pk,
            team_b=None,
            scheduled_at=KICK_OFF,
            venue="Cage 2",
            by=staff,
        )
        assert (final.team_a_id, final.team_a_source) == (t2_teams[2].pk, "")
        assert final.team_b_source == "League #2"
        assert (final.scheduled_at, final.venue) == (KICK_OFF, "Cage 2")
        with pytest.raises(ts.TournamentServiceError) as e:  # not in this tournament
            ts.update_fixture(
                final, team_a=teams[0].pk, team_b=None, scheduled_at=None, venue="", by=staff
            )
        assert e.value.code == ts.BAD_TEAMS
        with pytest.raises(ts.TournamentServiceError):
            ts.update_fixture(
                final,
                team_a=t2_teams[0].pk,
                team_b=t2_teams[0].pk,
                scheduled_at=None,
                venue="",
                by=staff,
            )

    def test_changing_a_team_clears_its_squad(self, staff):
        t = cup()
        teams = entered(t, 3, by=staff)
        m = ts.generate_fixtures(t, ts.FixturePlan(), by=staff)[0]
        reg = Registration.objects.get(tournament=t, team_id=m.team_a_id)
        match_services.select_squad(m, m.team_a_id, [p.pk for p in reg.squad.all()])
        spare = next(x for x in teams if x.pk not in (m.team_a_id, m.team_b_id))
        ts.update_fixture(
            m, team_a=spare.pk, team_b=m.team_b_id, scheduled_at=None, venue="", by=staff
        )
        assert not MatchSquad.objects.filter(match=m).exists()

    def test_swap_and_reorder(self, staff):
        t = cup()
        entered(t, 3, by=staff)
        m1, m2, m3 = ts.generate_fixtures(
            t, ts.FixturePlan(first_match_at=KICK_OFF, minutes_between=20), by=staff
        )
        a, b = m1.team_a_id, m1.team_b_id
        m1 = ts.swap_sides(m1, by=staff)
        assert (m1.team_a_id, m1.team_b_id) == (b, a)
        m1 = ts.move_fixture(m1, +1, by=staff)
        m2.refresh_from_db()
        assert (m1.number, m2.number) == (2, 1)
        assert m2.scheduled_at == KICK_OFF  # the times stay in slot order
        assert ts.move_fixture(m2, -1, by=staff).number == 1  # already first
        assert ts.move_fixture(m3, +1, by=staff).number == 3  # already last

    def test_started_matches_are_locked(self, staff):
        t = cup()
        entered(t, 2, by=staff)
        (m,) = ts.generate_fixtures(t, ts.FixturePlan(), by=staff)
        play(m, m.team_a)
        for action in (
            lambda: ts.swap_sides(m, by=staff),
            lambda: ts.move_fixture(m, 1, by=staff),
            lambda: ts.update_fixture(
                m, team_a=None, team_b=None, scheduled_at=None, venue="", by=staff
            ),
        ):
            with pytest.raises(ts.TournamentServiceError) as e:
                action()
            assert e.value.code == ts.MATCH_STARTED


class TestScorers:
    def test_assign_by_email_and_remove(self, staff):
        t = cup()
        entered(t, 2, by=staff)
        (m,) = ts.generate_fixtures(t, ts.FixturePlan(), by=staff)
        aadi = make_user("Aadi@Example.com")
        a = ts.assign_scorer(m, " aadi@example.com ", by=staff)
        assert (a.user, a.active, a.assigned_by) == (aadi, True, staff)
        ts.remove_scorer(a, by=staff)
        assert not ScorerAssignment.objects.get(pk=a.pk).active
        assert ts.assign_scorer(m, "aadi@example.com", by=staff).active  # back on
        with pytest.raises(ts.TournamentServiceError) as e:
            ts.assign_scorer(m, "nobody@example.com", by=staff)
        assert e.value.code == ts.UNKNOWN_USER


def test_stage_kinds_match_the_generator():
    """The knockout generator's stage names must be Stage.Kind values."""
    assert {"quarter_final", "semi_final", "final", "third_place"} <= set(Stage.Kind.values)
    assert set(ts._KO_ORDER) <= set(Stage.Kind.values)


def test_match_codes_fit():
    assert Match._meta.get_field("code").max_length >= len("QF4")
