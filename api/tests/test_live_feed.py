import pytest
from django.urls import reverse

from matches.tests.factories import Scorer, make_match, make_team, make_tournament, register, start

pytestmark = pytest.mark.django_db
URL = "/api/v1/live/"


def test_url():
    assert reverse("api:live") == URL


def test_nothing_live_is_an_empty_list(client):
    a, b = make_team("Avadi Aces", 3), make_team("Besant Blasters", 3)
    make_match(a, b)  # scheduled, not live
    r = client.get(URL)
    assert r.status_code == 200
    assert r.json() == {"matches": []}
    assert r["Access-Control-Allow-Origin"] == "*"
    assert r["Cache-Control"] == "no-cache"


def test_a_live_match_carries_the_score_card(client):
    a, b = make_team("Avadi Aces", 3), make_team("Besant Blasters", 3)
    t = make_tournament("Summer Cup")
    register(t, *a), register(t, *b)
    match = start(make_match(a, b, tournament=t), a[0])
    s = Scorer(match)
    s.four()
    s.ball(1)
    s.wide()

    card = client.get(URL).json()["matches"][0]
    assert card["id"] == match.pk
    assert card["url"] == f"/m/{match.pk}/"
    assert card["tournament"] == "Summer Cup"
    assert [t["batting"] for t in card["teams"]] == [True, False]
    assert card["score"]["runs"] == 6
    assert card["score"]["wickets"] == 0
    assert len(card["batters"]) == 2
    assert sum(b["on_strike"] for b in card["batters"]) == 1
    assert card["bowler"]["name"]
    assert [c["tone"] for c in card["over"][:3]] == ["boundary", "run", "extra"]


def test_unchanged_board_answers_304_and_a_new_ball_changes_it(client):
    a, b = make_team("Avadi Aces", 3), make_team("Besant Blasters", 3)
    match = start(make_match(a, b), a[0])
    etag = client.get(URL)["ETag"]
    again = client.get(URL, HTTP_IF_NONE_MATCH=etag)
    assert again.status_code == 304
    assert again["Access-Control-Allow-Origin"] == "*"
    Scorer(match).ball(2)
    assert client.get(URL, HTTP_IF_NONE_MATCH=etag).status_code == 200


def test_private_tournament_matches_are_left_out(client):
    t = make_tournament("Secret Cup")
    t.is_public = False
    t.save()
    a, b = make_team("Avadi Aces", 3), make_team("Besant Blasters", 3)
    register(t, *a), register(t, *b)
    start(make_match(a, b, tournament=t), a[0])
    assert client.get(URL).json() == {"matches": []}
