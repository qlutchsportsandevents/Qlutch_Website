"""M6: the points table against hand-worked NRR, leaderboards, awards and MVP weights."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest
from django.urls import reverse

from core.models import AuditLog
from matches import services
from matches.engine_io import ball_to_event
from matches.models import Match
from matches.tests.factories import (
    Scorer,
    make_group,
    make_match,
    make_team,
    make_tournament,
    make_user,
    register,
    start,
)
from scoring import WicketType
from scoring.mvp import MvpWeights
from stats.leaderboards import leaderboards, ranked
from stats.models import PlayerMatchStats
from tournaments import awards
from tournaments.models import Award, Tournament
from tournaments.services import TournamentServiceError

pytestmark = pytest.mark.django_db


def table(group):
    return [
        (s.team.name, s.played, s.won, s.points, s.runs_for, s.balls_faced, str(s.nrr))
        for s in group.standings.select_related("team").order_by("position")
    ]


@pytest.fixture
def league():
    """1-over matches, 3 a side: two wickets and the innings is over."""
    t = make_tournament(overs_per_innings=1, players_per_side=3, min_balls_for_strike_rate=6)
    sides = {n: make_team(n, players=3) for n in ("Avadi", "Besant", "Chetpet")}
    for team, squad in sides.values():
        register(t, team, squad)
    group = make_group(t, [team for team, _ in sides.values()])
    return t, group, sides


def game(t, group, first, second):
    match = make_match(first, second, tournament=t, group=group)
    return match, Scorer(start(match, first[0]))


def test_nrr_matches_the_hand_worked_example_and_follows_ball_edits(league):
    t, group, s = league
    a, b, c = s["Avadi"], s["Besant"], s["Chetpet"]

    # M1: Avadi 6 off 6 (six singles); Besant 4 off 6. Avadi by 2 runs.
    _, sc = game(t, group, a, b)
    for _ in range(6):
        sc.ball(1)
    for runs in (1, 1, 1, 1, 0, 0):
        sc.ball(runs)

    # M2: Besant all out for 0 off 2 balls (charged the full over); Chetpet 4 off 1.
    _, sc = game(t, group, b, c)
    sc.out()
    sc.out()
    sc.four()

    # M3: Avadi 36 (six sixes); Chetpet 0 off 6.
    m3, sc = game(t, group, a, c)
    for _ in range(6):
        sc.six()
    sc.dots(6)

    # By hand, NRR = runs for / overs faced - runs against / overs bowled:
    # Avadi    42/2      -  4/2      = +19.000
    # Chetpet   4/(7/6)  - 36/2      = 3.4286 - 18     = -14.571
    # Besant    4/2      - 10/(7/6)  = 2 - 8.5714      =  -6.571
    assert table(group) == [
        ("Avadi", 2, 2, 4, 42, 12, "19.000"),
        ("Chetpet", 2, 1, 2, 4, 7, "-14.571"),
        ("Besant", 2, 0, 0, 4, 12, "-6.571"),
    ]

    # The scorer fixes a six in M3 that was really a four: the table follows.
    six = m3.balls.order_by("seq").first()
    services.edit_ball(six, replace(ball_to_event(six), runs=4), by=None, reason="was a four")
    assert table(group)[0] == ("Avadi", 2, 2, 4, 40, 12, "18.000")
    assert table(group)[1][-1] == "-13.571"  # 3.4286 - 34/2


def test_points_change_rebuilds_the_table(league):
    from tournaments.services import save_tournament

    t, group, s = league
    _, sc = game(t, group, s["Avadi"], s["Besant"])
    sc.six()
    sc.dots(5)
    sc.dots(6)
    assert table(group)[0][:4] == ("Avadi", 1, 1, 2)
    rules = t.rules
    rules.points_win = 3
    save_tournament(t, rules, by=None)
    assert table(group)[0][:4] == ("Avadi", 1, 1, 3)


@pytest.fixture
def played(league):
    """Avadi 1 bats well; Besant 1 bowls well and holds a catch."""
    t, group, s = league
    a, b, c = s["Avadi"], s["Besant"], s["Chetpet"]
    _, sc = game(t, group, a, b)  # Besant 1 bowls the over
    sc.six()
    sc.four()
    sc.out(WicketType.CAUGHT, fielders=(b[1][0].pk,))
    sc.dots(3)
    sc.dots(6)
    _, sc = game(t, group, c, a)  # Chetpet 1 off the over; Avadi 1 wins it first ball
    sc.ball(1)
    sc.dots(5)
    sc.six()
    return t, s


def test_leaderboards_rank_by_totals_and_apply_minimums(played):
    t, s = played
    avadi1 = s["Avadi"][1][0].display_name
    boards = {b.key: b for b in leaderboards(t)}
    runs = boards["runs"].rows
    assert (runs[0]["name"], runs[0]["value"]) == (avadi1, "16")  # 10 + 6
    # Strike rate needs 6 balls faced: Avadi 1 faced 3 + 1 = 4, so isn't listed.
    assert avadi1 not in [r["name"] for r in boards["strike_rate"].rows]
    assert boards["strike_rate"].note == "Minimum 6 balls faced"
    # Economy needs 18 balls (the default), so nobody qualifies in 1-over matches.
    assert boards["economy"].rows == []
    assert boards["catches"].rows[0]["name"] == s["Besant"][1][0].display_name
    wkts = ranked(t, "wickets")
    assert wkts[0].wickets == 1


def test_close_computes_awards_and_keeps_overrides(played):
    t, s = played
    staff = make_user("boss@example.com", is_staff=True)
    made = {a.kind: a for a in awards.close_tournament(t, by=staff)}
    t.refresh_from_db()
    assert t.status == Tournament.Status.COMPLETED
    assert made[Award.Kind.TOP_BATTER].player == s["Avadi"][1][0]
    assert made[Award.Kind.TOP_BATTER].computed_value == "16 runs"
    assert made[Award.Kind.BEST_FIELDER].player == s["Besant"][1][0]
    top_mvp = ranked(t, "mvp")[0]
    assert made[Award.Kind.PLAYER_OF_TOURNAMENT].player_id == top_mvp.player

    pick = s["Chetpet"][1][2]
    with pytest.raises(TournamentServiceError) as e:
        awards.override_award(t, Award.Kind.TOP_BATTER, pick, "  ", by=staff)
    assert e.value.code == awards.NEEDS_REASON
    outsider = make_team("Outsiders", players=1)[1][0]
    with pytest.raises(TournamentServiceError) as e:
        awards.override_award(t, Award.Kind.TOP_BATTER, outsider, "why not", by=staff)
    assert e.value.code == awards.NOT_IN_TOURNAMENT

    awards.override_award(t, Award.Kind.TOP_BATTER, pick, "Sportsmanship", by=staff)
    again = {a.kind: a for a in awards.close_tournament(t, by=staff)}
    assert again[Award.Kind.TOP_BATTER].player == pick
    assert again[Award.Kind.TOP_BATTER].override_reason == "Sportsmanship"

    back = awards.clear_override(t, Award.Kind.TOP_BATTER, by=staff)
    assert back.player == s["Avadi"][1][0]
    assert not back.is_override
    assert awards.clear_override(t, Award.Kind.TOP_BATTER, by=staff) is None
    actions = set(AuditLog.objects.values_list("action", flat=True))
    assert {"close_tournament", "override_award", "clear_award_override"} <= actions


def test_close_needs_a_scored_match():
    t = make_tournament()
    with pytest.raises(TournamentServiceError) as e:
        awards.close_tournament(t, by=None)
    assert e.value.code == awards.NO_STATS


def test_new_mvp_weights_rescore_played_matches(played):
    t, s = played
    catcher = s["Besant"][1][0]
    before = PlayerMatchStats.objects.get(player=catcher).mvp_points
    weights = replace(MvpWeights(), catch=Decimal("30"))
    assert awards.set_mvp_weights(t, weights, by=None) == 2
    after = PlayerMatchStats.objects.get(player=catcher).mvp_points
    assert after - before == 22
    t.rules.refresh_from_db()
    assert t.rules.mvp().catch == 30


# --- Pages -----------------------------------------------------------------------------------


class TestPublicPages:
    def test_table_shows_signed_nrr_and_qualifiers(self, client, league):
        t, group, s = league
        t.status = Tournament.Status.LIVE
        t.save()
        url = reverse("tournaments:table", args=[t.slug])
        page = client.get(url).content.decode()
        assert "Avadi" in page  # zero rows before anything is played
        assert "0.000" in page

        _, sc = game(t, group, s["Avadi"], s["Besant"])
        sc.six()
        sc.dots(5)
        sc.dots(6)
        Match.objects.create(tournament=t, team_a_source="League #1", team_b_source="League #2")
        page = client.get(url).content.decode()
        assert "+6.000" in page
        assert "-6.000" in page
        assert page.count('class="qualifies') == 2
        assert page.count("qualifies cutline") == 1  # the line falls under 2nd place
        assert "Top 2 go through" in page

    def test_leaders_page_and_awards_on_overview(self, client, played):
        t, s = played
        t.status = Tournament.Status.LIVE
        t.save()
        page = client.get(reverse("tournaments:leaders", args=[t.slug])).content.decode()
        assert "Most runs" in page
        assert s["Avadi"][1][0].display_name in page
        assert "Nobody has qualified yet" in page  # economy: nobody bowled 18 balls

        overview = reverse("tournaments:overview", args=[t.slug])
        assert "Awards" not in client.get(overview).content.decode()
        awards.close_tournament(t, by=None)
        page = client.get(overview).content.decode()
        assert "Player of the Tournament" in page
        assert "16 runs" in page

    def test_no_table_tab_without_a_league(self, client):
        t = make_tournament()
        t.status = Tournament.Status.LIVE
        t.save()
        assert client.get(reverse("tournaments:table", args=[t.slug])).status_code == 404
        page = client.get(reverse("tournaments:overview", args=[t.slug])).content.decode()
        assert reverse("tournaments:table", args=[t.slug]) not in page

    def test_private_tournament_pages_are_hidden(self, client, league):
        t, _, _ = league  # draft
        for name in ("table", "leaders"):
            assert client.get(reverse(f"tournaments:{name}", args=[t.slug])).status_code == 404


class TestStaffPages:
    @pytest.fixture
    def boss(self, client):
        user = make_user("boss@example.com", is_staff=True)
        client.force_login(user)
        return user

    def test_close_override_and_clear(self, client, boss, played):
        t, s = played
        url = reverse("staff:awards", args=[t.slug])
        act = reverse("staff:awards_action", args=[t.slug])
        page = client.get(url).content.decode()
        assert "not published yet" in page
        client.post(act, {"action": "close"})
        t.refresh_from_db()
        assert t.status == Tournament.Status.COMPLETED
        assert t.awards.count() == 4

        pick = s["Chetpet"][1][1]
        response = client.post(
            act, {"action": "override", "kind": "top_batter", "player": pick.pk}, follow=True
        )
        assert "Pick a player and say why" in response.content.decode()
        client.post(
            act,
            {"action": "override", "kind": "top_batter", "player": pick.pk, "reason": "Fair play"},
        )
        assert t.awards.get(kind="top_batter").player == pick
        assert "Overridden: Fair play" in client.get(url).content.decode()
        client.post(act, {"action": "clear", "kind": "top_batter"})
        assert t.awards.get(kind="top_batter").player == s["Avadi"][1][0]
        response = client.post(act, {"action": "clear", "kind": "nope"}, follow=True)
        assert response.status_code == 200

    def test_close_without_matches_is_explained(self, client, boss, league):
        t, _, _ = league
        assert (
            "Come back once" in client.get(reverse("staff:awards", args=[t.slug])).content.decode()
        )
        response = client.post(
            reverse("staff:awards_action", args=[t.slug]), {"action": "close"}, follow=True
        )
        assert "No match has been scored" in response.content.decode()

    def test_mvp_form_rescores(self, client, boss, played):
        t, _ = played
        url = reverse("staff:mvp", args=[t.slug])
        form = client.get(url).context["form"]
        data = {name: form[name].initial for name in form.fields} | {"catch": "30"}
        response = client.post(url, data, follow=True)
        assert "2 played matches re-scored" in response.content.decode()
        t.rules.refresh_from_db()
        assert t.rules.mvp().catch == 30
        response = client.post(url, data | {"wicket": "-1"})
        assert response.status_code == 200  # invalid: shown again

    def test_players_cannot_reach_awards(self, client, league):
        t, _, _ = league
        client.force_login(make_user("p@example.com"))
        assert client.get(reverse("staff:awards", args=[t.slug])).status_code == 403
        assert client.get(reverse("staff:mvp", args=[t.slug])).status_code == 403
