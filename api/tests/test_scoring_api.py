"""M8: the scoring API the offline scorer syncs to. Every write must be safe to resend."""

from __future__ import annotations

import json
import uuid

import pytest
from django.test import Client
from django.urls import reverse

from matches.engine_io import match_state
from matches.models import Ball, BallEditLog, Match, ScorerAssignment
from matches.tests.factories import make_match, make_user, start
from scoring import next_ball

pytestmark = pytest.mark.django_db


@pytest.fixture
def scorer():
    return make_user("scorer@example.com")


@pytest.fixture
def live(league, scorer):
    tournament, group, teams = league
    m = make_match(teams[0], teams[1], tournament=tournament, group=group, number=1)
    ScorerAssignment.objects.create(match=m, user=scorer)
    return start(m, teams[0][0])


@pytest.fixture
def api(client, scorer):
    client.force_login(scorer)
    return client


def u(name, match):
    return reverse(f"api:{name}", args=[match.pk])


def delivery(match, **kw):
    """The next delivery as the offline scorer would send it."""
    nb = next_ball(match_state(match))
    pool = list(nb.available_batters)
    ev = {
        "kind": "delivery",
        "striker": nb.striker or pool.pop(0),
        "non_striker": nb.non_striker if nb.non_striker or nb.alone else pool.pop(0),
        "bowler": nb.bowler or nb.eligible_bowlers[0],
        "runs": 0,
        "extra": "none",
    }
    ev.update(kw)
    return ev


def send(client, match, event, *, ball_id=None, expected_seq=None):
    body = {
        "id": str(ball_id or uuid.uuid4()),
        "expected_seq": match.balls.count() if expected_seq is None else expected_seq,
        "event": event,
        "recorded_at": "2026-12-06T18:30:00+05:30",
    }
    return client.post(u("balls", match), json.dumps(body), content_type="application/json")


def undo(client, match, ball_id):
    return client.post(
        u("undo", match), json.dumps({"ball_id": str(ball_id)}), content_type="application/json"
    )


class TestAccess:
    def test_scorers_only(self, client, live):
        assert client.get(u("scoring", live)).status_code in (401, 403)
        client.force_login(make_user())
        assert client.get(u("scoring", live)).status_code == 403
        assert send(client, live, {}).status_code == 403
        assert undo(client, live, uuid.uuid4()).status_code == 403

    def test_csrf_is_checked_for_session_users(self, live, scorer):
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(scorer)
        response = send(strict, live, delivery(live))
        assert response.status_code == 403
        assert not live.balls.exists()


class TestSnapshot:
    def test_shape(self, api, live):
        snap = api.get(u("scoring", live)).json()
        assert snap["match"] == live.pk
        assert snap["seq"] == 0
        assert snap["last_ball"] is None
        assert snap["before_last"] is None
        inn = snap["innings"]
        assert inn["number"] == 1
        assert inn["runs"] == 0
        assert inn["over"] is None
        assert inn["rules"]["balls_per_over"] == 6
        assert set(snap["names"]) >= {str(p) for p in inn["batting_lineup"]}

        r = send(api, live, delivery(live, runs=4, boundary=True))
        snap = api.get(u("scoring", live)).json()
        assert snap["seq"] == 1
        assert snap["last_ball"] == r.json()["id"]
        assert snap["before_last"]["runs"] == 0
        assert snap["innings"]["over"]["cells"] == [
            {"mark": "4", "tone": "boundary", "legal": True}
        ]

    def test_not_started(self, api, league, scorer):
        _, _, teams = league
        m = make_match(teams[0], teams[1])
        ScorerAssignment.objects.create(match=m, user=scorer)
        assert api.get(u("scoring", m)).json()["code"] == "not_started"

    def test_scorer_page_embeds_it(self, api, live):
        page = api.get(reverse("scorer:screen", args=[live.pk])).content.decode()
        assert 'id="scorer-snapshot"' in page
        assert 'data-api="/api/v1/matches/' in page
        assert "js/offline.js" in page


class TestRecordBall:
    def test_new_then_duplicate(self, api, live):
        ball_id = uuid.uuid4()
        first = send(api, live, delivery(live, runs=1), ball_id=ball_id, expected_seq=0)
        assert first.status_code == 201
        assert first.json() == {"id": str(ball_id), "seq": 0, "created": True}
        again = send(api, live, delivery(live, runs=1), ball_id=ball_id, expected_seq=0)
        assert again.status_code == 200
        assert again.json()["created"] is False
        assert live.balls.count() == 1
        ball = live.balls.get()
        assert ball.client_recorded_at is not None
        assert ball.scored_by is not None

    def test_seq_conflict(self, api, live):
        send(api, live, delivery(live))
        r = send(api, live, delivery(live), expected_seq=0)
        assert r.status_code == 409
        assert r.json()["code"] == "seq_conflict"
        assert r.json()["server_seq"] == 1

    @pytest.mark.parametrize(
        "body",
        [
            {"id": "nope", "expected_seq": 0, "event": {}},
            {"id": str(uuid.uuid4()), "expected_seq": "x", "event": {}},
            {"id": str(uuid.uuid4()), "expected_seq": 0, "event": {"kind": "penalty"}},
            {"id": str(uuid.uuid4()), "expected_seq": 0, "event": {"extra": "huge"}},
            {"id": str(uuid.uuid4()), "expected_seq": 0, "event": {"wicket": "out"}},
            {"id": str(uuid.uuid4()), "expected_seq": 0, "event": {"striker": True}},
            {
                "id": str(uuid.uuid4()),
                "expected_seq": 0,
                "event": {"wicket": {"kind": "lbw", "fielders": [1, 2, 3]}},
            },
        ],
    )
    def test_unreadable(self, api, live, body):
        r = api.post(u("balls", live), json.dumps(body), content_type="application/json")
        assert r.status_code == 400
        assert r.json()["code"] == "bad_request"
        assert not live.balls.exists()

    def test_engine_says_no(self, api, live):
        ev = delivery(
            live, wicket={"kind": "lbw", "player_out": None, "fielders": []}, extra="wide"
        )
        ev["wicket"]["player_out"] = ev["striker"]
        r = send(api, live, ev)
        assert r.status_code == 422
        assert "isn't possible" in r.json()["detail"]
        assert not live.balls.exists()

    def test_closed_match(self, api, live):
        Match.objects.filter(pk=live.pk).update(status=Match.Status.ABANDONED)
        r = send(api, live, delivery(live))
        assert r.status_code == 422


class TestUndo:
    def test_undo_is_idempotent(self, api, live):
        a = send(api, live, delivery(live, runs=1)).json()["id"]
        b = send(api, live, delivery(live, runs=2)).json()["id"]
        r = undo(api, live, a)
        assert r.status_code == 409
        assert r.json()["code"] == "not_last_ball"
        assert undo(api, live, b).json() == {"undone": True, "seq": 1}
        assert undo(api, live, b).json() == {"undone": False, "seq": 1}
        assert BallEditLog.objects.filter(action=BallEditLog.Action.UNDO).count() == 1
        assert undo(api, live, "x").status_code == 400

    def test_an_undone_ball_never_comes_back(self, api, live):
        ev = delivery(live, runs=1)
        ball_id = uuid.uuid4()
        send(api, live, ev, ball_id=ball_id, expected_seq=0)
        undo(api, live, ball_id)
        late = send(api, live, ev, ball_id=ball_id, expected_seq=0)  # a stray late copy
        assert late.status_code == 422
        assert late.json()["code"] == "ball_undone"
        assert not live.balls.exists()


def test_retry_storm_leaves_no_duplicates(api, live):
    """The offline queue resent in full: every request three times, in order. Eight
    balls with a wicket and an undo must land exactly once each, in the order tapped."""
    plan = [
        {"runs": 1},
        {"runs": 4, "boundary": True},
        {"extra": "wide", "extra_runs": 0},
        {"runs": 0},
        "wicket",
        {"runs": 2},
        "undo",
        {"runs": 6, "boundary": True},
        {"runs": 0},
    ]
    kept = []
    for step in plan:
        if step == "undo":
            gone = kept.pop()
            replies = [undo(api, live, gone) for _ in range(3)]
            assert [r.json()["undone"] for r in replies] == [True, False, False]
            continue
        if step == "wicket":
            ev = delivery(live, wicket={"kind": "bowled", "fielders": []})
            ev["wicket"]["player_out"] = ev["striker"]
        else:
            ev = delivery(live, **step)
        ball_id, seq = uuid.uuid4(), live.balls.count()
        replies = [send(api, live, ev, ball_id=ball_id, expected_seq=seq) for _ in range(3)]
        assert [r.status_code for r in replies] == [201, 200, 200]
        kept.append(str(ball_id))

    stored = list(Ball.objects.filter(match=live).order_by("seq").values_list("id", "seq"))
    assert [str(i) for i, _ in stored] == kept
    assert [s for _, s in stored] == list(range(len(kept)))
    assert len(kept) == 7
    first = match_state(live).innings[0]  # a one-over match: six legal balls close it
    assert (first.runs, first.wickets, first.legal_balls) == (1 + 4 + 1 + 0 + 0 + 6 + 0, 1, 6)
    assert first.complete
