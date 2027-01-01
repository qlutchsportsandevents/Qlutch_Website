"""Tournaments in the app: the website's pages as JSON, hidden from the same people."""

from __future__ import annotations

import pytest

from core.models import Sport
from matches.tests.factories import (
    Scorer,
    make_group,
    make_match,
    make_team,
    make_tournament,
    register,
    start,
)
from organisers.models import Organiser
from tournaments.models import Stage

pytestmark = pytest.mark.django_db
LIST = "/api/v1/tournaments/"


def published(name="Open Cup", **fields):
    t = make_tournament(name, overs_per_innings=1, players_per_side=3)
    for key, value in ({"is_public": True, "status": "live"} | fields).items():
        setattr(t, key, value)
    t.save()
    return t


def get(client, t):
    return client.get(f"{LIST}{t.slug}/")


def test_only_public_ones_are_there(client):
    seen = published()
    hidden = [published("Draft", status="draft"), published("Private", is_public=False)]
    assert [t["slug"] for t in client.get(LIST).json()["tournaments"]] == [seen.slug]
    assert get(client, seen).status_code == 200
    assert [get(client, t).status_code for t in hidden] == [404, 404]


def test_another_organisers_opens_by_link_until_they_are_suspended(client):
    organiser = Organiser.objects.create(name="Smash", whatsapp="919800000002", email="s@s.test")
    t = published(organiser=organiser)
    assert client.get(LIST).json()["tournaments"] == []
    assert get(client, t).json()["run_by"] == "Smash"
    organiser.is_active = False
    organiser.save()
    assert get(client, t).status_code == 404


def test_matches_and_table(client, django_assert_max_num_queries):
    t = published()
    a, b = make_team("Kings", players=3), make_team("Queens", players=3)
    register(t, *a)
    register(t, *b)
    group = make_group(t, [a[0], b[0]])
    match = start(make_match(a, b, tournament=t, group=group), a[0])
    scorer = Scorer(match)
    scorer.six()
    scorer.dots(11)
    final = Stage.objects.create(tournament=t, kind=Stage.Kind.FINAL, name="Final", order=9)
    t.matches.create(
        stage=final, team_a_source="League #1", team_b_source="League #2", code="F", number=2
    )

    with django_assert_max_num_queries(12):
        data = get(client, t).json()
    played, to_come = (stage["matches"][0] for stage in data["stages"])
    assert played["winner"] == "a"
    assert "Kings won" in played["result_text"]
    assert played["url"] == f"/m/{match.pk}/"
    assert (to_come["a"], to_come["decided"], to_come["url"]) == (
        "League #1",
        {"a": False, "b": False},
        None,
    )
    assert data["decider"]["short"] == "NRR"
    first, second = data["tables"][0]["rows"]
    assert (first["team"], first["record"], first["points"]) == ("Kings", "1 won, 0 lost", 2)
    assert first["decider"].startswith("+")
    assert (second["record"], second["qualifies"]) == ("0 won, 1 lost", True)


@pytest.mark.parametrize("sport", Sport.values)
def test_every_sport_has_a_table_before_it_starts(client, sport):
    t = published(sport=sport)
    make_group(t, [make_team("Kings")[0], make_team("Queens")[0]])
    data = get(client, t).json()
    assert data["stages"] == []
    assert [r["points"] for r in data["tables"][0]["rows"]] == [0, 0]
    assert data["decider"]["name"]
