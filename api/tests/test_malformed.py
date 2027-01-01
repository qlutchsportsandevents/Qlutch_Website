"""Whatever a phone sends, the API answers: it never falls over."""

from __future__ import annotations

import copy
import json
import random

import pytest

from core.models import Sport
from matches.models import MatchSquad

from .test_matches_api import body, me, send, uid  # noqa: F401 (me is a fixture)

pytestmark = pytest.mark.django_db

ODD = [
    *[None, True, 0, -1, 2, 2**31, 2**63, 10**30, 1.5, float("nan"), float("inf")],
    *["", "a1", "b99", "\x00", "x\x00y", "\ud83c", "\u202eabc", "x" * 5000, "0" * 32],
    *[[], {}, [None], [{}], {"kind": "ball"}, ["a1", "a1"]],
]


def places(data, here=()):
    if here:
        yield here
    items = data.items() if isinstance(data, dict) else ()
    for key, value in enumerate(data) if isinstance(data, list) else items:
        yield from places(value, (*here, key))


def spoil(data, rng):
    """`data` with one thing in it missing or replaced by something odd."""
    data = copy.deepcopy(data)
    *way, last = rng.choice(list(places(data)))
    inside = data
    for key in way:
        inside = inside[key]
    if rng.random() < 0.15:
        del inside[last]
    else:
        inside[last] = copy.deepcopy(rng.choice(ODD))
    return data


def first_events(sport):
    if sport != "cricket":
        side = {} if sport == "football" else {"side": "a"}
        start = {"kind": "start" if sport == "football" else "serve", "at": 1} | side
        then = {"kind": "goal", "side": "a", "name": "Arun", "own": False, "penalty": False}
        then = then if sport == "football" else {"kind": "rally", "side": "a"}
        return [start | {"id": uid()}, then | {"at": 2, "id": uid()}]
    ball = {"kind": "delivery", "striker": "a1", "non_striker": "a2", "bowler": "b1", "runs": 1}
    out = {"kind": "caught", "player_out": "a2", "fielders": ["b2"]}
    return [
        ball | {"id": uid()},
        ball | {"id": uid(), "striker": "a2", "non_striker": "a1", "runs": 0, "wicket": out},
    ]


@pytest.mark.parametrize("sport", Sport.values)
def test_nothing_sent_can_break_it(client, me, sport, monkeypatch):  # noqa: F811
    monkeypatch.setattr(
        "rest_framework.throttling.SimpleRateThrottle.allow_request", lambda *_: True
    )
    rng = random.Random(sport)
    client.raise_request_exception = False
    match = send(client, "/api/v1/matches/", body(sport)).json()
    here = f"/api/v1/matches/{match['id']}/"
    good = {"after": None, "undo": [], "device": uid(), "number": 1, "close": None}
    good["events"] = first_events(sport)
    assert send(client, here + "sync/", good).status_code == 200
    names = {side: body(sport)[side] for side in "ab"}
    for _ in range(60):
        for url, data in (
            ("/api/v1/matches/", body(sport)),
            (here + "sync/", good | {"number": rng.randrange(2, 10**9)}),
            (here + "names/", names),
        ):
            sent = spoil(data, rng)
            assert send(client, url, sent).status_code < 500, (url, json.dumps(sent)[:500])
    assert client.get(here).status_code == 200


def test_half_an_emoji_is_dropped(client, me):  # noqa: F811
    data = body("cricket")
    data["a"]["players"][0] = "Arun\ud83c"
    match = send(client, "/api/v1/matches/", data).json()
    assert MatchSquad.objects.filter(match=match["id"], player__display_name="Arun").exists()
