"""A tournament in every sport but cricket, from the staff form to the champions."""

from __future__ import annotations

import json
import random
import uuid

import pytest
from django.core.cache import cache
from django.urls import reverse

import sports
from core.models import Sport
from matches import services, sync
from matches.models import Match
from matches.tests.factories import make_team, make_user
from sports.tests import make_vectors
from stats.services import rebuild_standings
from teams.models import Team
from tournaments import services as ts
from tournaments.champions import champion_team
from tournaments.forms import SportRulesForm
from tournaments.models import Group, Registration, Tournament, TournamentRules

pytestmark = pytest.mark.django_db

OTHERS = [s for s in Sport.values if s != Sport.CRICKET]
QUICK = {
    "badminton": {"length": 4, "doubles": "yes"},
    "pickleball": {"length": 0, "doubles": "yes", "side_out": ""},
    "volleyball": {"length": 2},
    "football": {"length": 4, "extra_minutes": 0, "points_tie": 1},
}


@pytest.fixture(autouse=True)
def fresh():
    cache.clear()


@pytest.fixture
def staff(client):
    user = make_user("staff@example.com", is_staff=True)
    client.force_login(user)
    return user


def new(client, sport, **extra) -> Tournament:
    win = 3 if sport == "football" else 2
    data = {
        "name": f"{sport} open",
        "format": "round_robin",
        "entry_fee": 0,
        "is_public": "on",
        "points_win": win,
        "points_loss": 0,
        "points_no_result": 1,
    }
    url = f"{reverse('staff:tournament_new')}?sport={sport}"
    response = client.post(url, data | QUICK[sport] | extra)
    assert response.status_code == 302, response.context["rules"].errors
    return Tournament.objects.get(name=data["name"])


def enter(t, n, by):
    for i in range(n):
        ts.create_team_for(t, f"{t.sport} side {i + 1}", "", by=by)


def play(match, rng, by):
    """A random match, sent the way the app sends it."""
    rules = sports.clean_rules(match.sport, sync.sport_io.current_rules(match))
    while True:
        events = make_vectors._play(rng, match.sport, rules)
        state = sports.replay(match.sport, rules, events)
        if state["phase"] == "done" and state["how"] != "abandoned":
            break
    sent = [e | {"id": str(uuid.uuid4())} for e in events]
    sync.sync(match, after=None, events=sent, undo=[], by=by)
    match.refresh_from_db()


@pytest.mark.parametrize("sport", OTHERS)
def test_from_the_form_to_the_champions(client, staff, sport):
    t = new(client, sport)
    assert (t.sport, t.organiser) == (sport, None)
    assert t.name in client.get(reverse("staff:tournament", args=[t.slug])).content.decode()
    enter(t, 4, staff)
    assert set(Team.objects.values_list("sport", flat=True)) == {sport}
    plan = {"qualifiers": 2, "minutes_between": 30}
    client.post(reverse("staff:fixtures", args=[t.slug]), plan)
    assert t.matches.count() == 7
    assert set(t.matches.values_list("sport", flat=True)) == {sport}
    client.post(reverse("staff:tournament_publish", args=[t.slug]), {"action": "publish"})

    rng = random.Random(sport)
    for m in t.matches.order_by("number"):
        m.refresh_from_db()  # the final's teams come from the table
        assert client.get(reverse("scorer:screen", args=[m.pk])).status_code == 200
        play(m, rng, staff)
        assert m.status == Match.Status.COMPLETED
        assert client.get(reverse("public:live", args=[m.pk])).status_code == 200
    t.refresh_from_db()
    assert t.status == Tournament.Status.LIVE

    client.logout()
    table = client.get(reverse("tournaments:table", args=[t.slug])).content.decode()
    assert f"{sport} side 1" in table
    assert "Net run rate" not in table
    page = client.get(reverse("tournaments:overview", args=[t.slug])).content.decode()
    assert t.get_sport_display() in page
    leaders = client.get(reverse("tournaments:leaders", args=[t.slug]))
    assert leaders.status_code == (200 if sport == "football" else 404)

    client.force_login(staff)
    finish = reverse("staff:awards", args=[t.slug])
    assert "Every match is done" in client.get(finish).content.decode()
    client.post(reverse("staff:awards_action", args=[t.slug]), {"action": "close"})
    t.refresh_from_db()
    final = t.matches.get(stage__kind="final")
    assert t.status == Tournament.Status.COMPLETED
    assert champion_team(t) == final.winner is not None
    assert final.winner.name in client.get(finish).content.decode()


class TestTheForm:
    def test_every_sport_is_offered(self, client, staff):
        for sport in Sport.values:
            page = client.get(f"{reverse('staff:tournament_new')}?sport={sport}").content.decode()
            assert "?sport=volleyball" in page
            assert ("Overs per innings" in page) == (sport == "cricket")
        assert client.get(f"{reverse('staff:tournament_new')}?sport=chess").status_code == 200

    def test_rules_are_kept_and_shown_again(self, client, staff):
        t = new(client, "pickleball", length=2, side_out="yes", doubles="")
        assert t.rules.sport_rules == {"best_of": 1, "points": 15, "doubles": False}
        assert t.rules.played_as == "One game to 15, singles"
        form = SportRulesForm(sport="pickleball", instance=t.rules)
        assert form.fields["length"].initial == 2
        assert (form.fields["doubles"].initial, form.fields["side_out"].initial) == ("", "yes")

    def test_rules_set_elsewhere_survive_the_form(self):
        rules = TournamentRules(sport_rules={"points": 17, "cap": None})
        form = SportRulesForm(sport="badminton", instance=rules)
        assert form.fields["length"].initial == SportRulesForm.KEPT
        data = {
            "length": SportRulesForm.KEPT,
            "points_win": 2,
            "points_loss": 0,
            "points_no_result": 1,
        }
        form = SportRulesForm(data, sport="badminton", instance=rules)
        assert form.is_valid(), form.errors
        assert form.save(commit=False).sport_rules == {"points": 17, "cap": None}

    def test_football_pays_three_for_a_win(self):
        assert SportRulesForm(sport="football")["points_win"].value() == 3


class TestTeamsPlayOneSport:
    def test_a_cricket_team_cant_enter_football(self, client, staff):
        t = new(client, "football")
        team, _ = make_team("Kings", players=2)
        with pytest.raises(ts.TournamentServiceError, match="plays cricket"):
            ts.add_registration(t, team, by=staff)
        assert "Kings" not in client.get(reverse("staff:teams", args=[t.slug])).content.decode()

    def test_its_captain_names_a_new_team(self, client, staff):
        t = new(client, "football")
        ts.publish(t, by=staff)
        team, squad = make_team("Kings", players=2)
        captain = squad[0].user
        team.memberships.filter(player=squad[0]).update(role="captain")
        client.force_login(captain)
        url = reverse("tournaments:register", args=[t.slug])
        assert "Name your team" in client.get(url).content.decode()
        assert "Name your team" in client.get(reverse("captain")).content.decode()
        client.post(url, {"name": "Kings"})  # the same name is free in another sport
        reg = Registration.objects.get(tournament=t)
        assert (reg.team.name, reg.team.sport) == ("Kings", "football")
        assert reg.team != team


def test_a_draw_of_lots_is_the_last_tie_break(client, staff):
    """Two badminton pairs that beat each other by the same score."""
    t = new(client, "badminton", length=1, doubles="")
    enter(t, 2, staff)
    client.post(reverse("staff:fixtures", args=[t.slug]), {"double_round_robin": "on"})
    for m, winner in zip(t.matches.order_by("number"), "aa", strict=True):
        points = [{"kind": "rally", "side": winner, "at": 1}] * 21
        events = [{"kind": "serve", "side": "a", "at": 1}, *points]
        sent = [e | {"id": str(uuid.uuid4())} for e in events]
        sync.sync(m, after=None, events=sent, undo=[], by=staff)
    group = Group.objects.get(stage__tournament=t)
    first, second = group.standings.order_by("position")
    assert first.points == second.points
    group.manual_order = [second.team_id, first.team_id]
    group.save()
    rebuild_standings(group)
    assert group.standings.get(position=1).team_id == second.team_id


def test_the_web_scorer_only_takes_cricket(client, staff):
    t = new(client, "volleyball")
    enter(t, 2, staff)
    client.post(reverse("staff:fixtures", args=[t.slug]), {"qualifiers": 0})
    m = t.matches.get()
    page = client.get(reverse("scorer:screen", args=[m.pk])).content.decode()
    assert "Qlutch app" in page
    toss = {"winner": m.team_a_id, "decision": "bat"}
    assert client.post(reverse("scorer:toss", args=[m.pk]), toss).status_code == 404
    with pytest.raises(services.MatchServiceError):
        services.start_match(m, toss_winner_id=m.team_a_id, decision="bat")


def test_top_scorers(client, staff):
    t = new(client, "football")
    enter(t, 2, staff)
    client.post(reverse("staff:fixtures", args=[t.slug]), {"qualifiers": 0})
    client.post(reverse("staff:tournament_publish", args=[t.slug]), {"action": "publish"})
    goal = {"kind": "goal", "side": "a", "at": 70_000}
    events = [
        {"kind": "start", "at": 1},
        goal | {"name": "Arun"},
        goal | {"name": "arun ", "penalty": True},
        goal | {"name": "Bala"},
        goal | {"name": "Dev", "own": True},
        goal,
    ]
    sent = [e | {"id": str(uuid.uuid4())} for e in events]
    sync.sync(t.matches.get(), after=None, events=sent, undo=[], by=staff)
    board = client.get(reverse("tournaments:leaders", args=[t.slug])).context["boards"][0]
    assert [(r["name"], r["value"]) for r in board.rows] == [("Arun", "2"), ("Bala", "1")]
    assert json.dumps(board.rows)


@pytest.mark.parametrize("sport", OTHERS)
def test_staff_settle_a_match_nobody_played(client, staff, sport):
    t = new(client, sport, format="knockout")
    enter(t, 4, staff)
    client.post(reverse("staff:fixtures", args=[t.slug]), {"minutes_between": 30})
    semi, _, final = t.matches.order_by("number")
    page, act = (reverse(f"staff:{n}", args=[semi.pk]) for n in ("match", "match_action"))
    assert "didn&#x27;t turn up" in client.get(page).content.decode().replace("'", "&#x27;")

    client.post(act, {"action": "absent_a"})
    semi.refresh_from_db()
    final.refresh_from_db()
    assert (semi.status, semi.winner_id) == (Match.Status.COMPLETED, semi.team_b_id)
    assert final.team_a_id == semi.team_b_id
    client.post(act, {"action": "absent_b"})  # settled already
    semi.refresh_from_db()
    assert semi.winner_id == semi.team_b_id

    assert "Take that back" in client.get(page).content.decode()
    client.post(act, {"action": "unsettle"})
    semi.refresh_from_db()
    final.refresh_from_db()
    assert (semi.status, final.team_a_id) == (Match.Status.SCHEDULED, None)

    client.post(act, {"action": "call_off"})
    semi.refresh_from_db()
    assert semi.status == Match.Status.ABANDONED
    client.post(act, {"action": "unsettle"})

    play(semi, random.Random(1), staff)
    client.post(act, {"action": "unsettle"})  # a match that was played stays played
    semi.refresh_from_db()
    assert semi.status == Match.Status.COMPLETED
    # The final has a side missing, so nobody can fail to turn up yet.
    client.post(reverse("staff:match_action", args=[final.pk]), {"action": "absent_a"})
    final.refresh_from_db()
    assert final.status == Match.Status.SCHEDULED


def test_cricket_is_settled_in_the_scorer(client, staff):
    (a, _), (b, _) = make_team("One", players=3), make_team("Two", players=3)
    match = Match.objects.create(team_a=a, team_b=b)
    act = reverse("staff:match_action", args=[match.pk])
    client.post(act, {"action": "absent_a"})
    match.refresh_from_db()
    assert match.status == Match.Status.SCHEDULED
