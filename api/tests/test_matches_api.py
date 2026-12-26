"""The app's match API: quick matches and syncing, for every sport."""

from __future__ import annotations

import json
import uuid

import pytest
from django.core.cache import cache
from django.urls import reverse

from accounts.models import PlayerProfile
from matches import quick, services
from matches.models import Ball, Match, MatchEvent
from matches.sync import Conflict, SyncError, plan
from matches.tests.factories import Scorer, make_group, make_match, make_team, make_tournament
from matches.tests.factories import make_user as user
from sports.tests import make_vectors
from teams.models import Team
from tournaments.models import Registration, Stage

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def fresh_throttles():
    cache.clear()


@pytest.fixture
def me(client):
    someone = user()
    client.force_login(someone)
    return someone


def send(client, url, data, method="post"):
    return getattr(client, method)(url, json.dumps(data), content_type="application/json")


def uid():
    return str(uuid.uuid4())


def body(sport="badminton", **extra):
    data = {
        "client_id": uid(),
        "sport": sport,
        "a": {"name": "Smashers", "players": []},
        "b": {"name": "Lobbers", "players": []},
        "rules": {},
    }
    if sport == "cricket":
        data["a"]["players"] = ["Arun", "Bala", "Chitra"]
        data["b"]["players"] = ["Dev", "Esha", "Farid"]
        data |= {"toss": "a", "decision": "bat", "rules": {"overs_per_innings": 1}}
    return data | extra


def make(client, sport="badminton", **extra) -> Match:
    response = send(client, reverse("api:matches"), body(sport, **extra))
    assert response.status_code == 201, response.content
    return Match.objects.get(pk=response.json()["id"])


def ev(kind, side=None, at=0, **data):
    return {"id": uid(), "kind": kind, "at": at, **({"side": side} if side else {}), **data}


def ball(striker="a1", non_striker="a2", bowler="b1", **data):
    return {
        "id": uid(),
        "kind": "delivery",
        "striker": striker,
        "non_striker": non_striker,
        "bowler": bowler,
        **data,
    }


def sync(client, match, events=(), after=None, undo=(), **extra):
    url = reverse("api:sync", args=[match.pk])
    return send(client, url, {"after": after, "events": list(events), "undo": list(undo), **extra})


def ids(client, match):
    detail = client.get(reverse("api:match", args=[match.pk])).json()
    return [e["id"] for e in detail["events"]]


class TestPlan:
    """The rule that decides whether a phone may change the server's log."""

    A, B, C, D = (uuid.UUID(int=i) for i in range(4))

    def events(self, *ids):
        return [{"id": i} for i in ids]

    def test_appending(self):
        change = plan([self.A], self.A, self.events(self.B), set())
        assert (change.drop, change.new, change.start) == ([], self.events(self.B), 1)

    def test_resending_changes_nothing(self):
        change = plan([self.A, self.B], self.A, self.events(self.B), set())
        assert (change.drop, change.new) == ([], [])

    def test_a_reply_that_got_lost(self):
        """B arrived but the phone never heard; it now sends B and C."""
        change = plan([self.A, self.B], self.A, self.events(self.B, self.C), set())
        assert (change.drop, change.new, change.start) == ([], self.events(self.C), 2)

    def test_undo_then_score(self):
        change = plan([self.A, self.B], self.A, self.events(self.C), {self.B})
        assert (change.drop, change.new) == ([self.B], self.events(self.C))

    def test_an_event_the_phone_never_saw_is_a_conflict(self):
        with pytest.raises(Conflict):
            plan([self.A, self.D], self.A, self.events(self.B), set())
        with pytest.raises(Conflict):
            plan([self.A, self.B, self.D], self.A, [], {self.B})

    def test_someone_undid_what_we_agreed_on(self):
        with pytest.raises(Conflict):
            plan([self.A], self.B, self.events(self.C), set())

    def test_the_same_event_twice(self):
        with pytest.raises(SyncError):
            plan([], None, self.events(self.A, self.A), set())


class TestQuickMatches:
    @pytest.mark.parametrize(
        "sport", ["badminton", "pickleball", "volleyball", "football", "cricket"]
    )
    def test_make_one_in_every_sport(self, client, me, sport):
        data = body(sport)
        first = send(client, reverse("api:matches"), data)
        again = send(client, reverse("api:matches"), data)
        assert (first.status_code, again.status_code) == (201, 200)
        assert first.json()["id"] == again.json()["id"]
        assert Match.objects.count() == 1
        match = Match.objects.get()
        assert match.created_by == me
        assert f"/x/{match.share_code}/" in first.json()["share_url"]
        listed = client.get(reverse("api:matches")).json()["matches"]
        assert [m["id"] for m in listed] == [match.pk]

    def test_needs_an_account(self, client):
        assert send(client, reverse("api:matches"), body()).status_code in (401, 403)

    def test_only_its_maker_can_touch_it(self, client, me):
        data = body()
        send(client, reverse("api:matches"), data)
        match = Match.objects.get()
        client.force_login(user())
        assert send(client, reverse("api:matches"), data).status_code == 400
        assert client.get(reverse("api:match", args=[match.pk])).status_code == 403
        assert sync(client, match, [ev("serve", "a")]).status_code == 403
        client.delete(reverse("api:match", args=[match.pk]))
        assert Match.objects.count() == 1

    def test_names_typed_for_it_stay_off_the_site(self, client, me):
        match = make(client, "cricket")
        player = PlayerProfile.objects.get(display_name="Arun")
        assert player.casual
        assert client.get(reverse("accounts:player", args=[player.slug])).status_code == 404
        assert client.get(reverse("teams:detail", args=[match.team_a.slug])).status_code == 404
        assert client.get(reverse("public:live", args=[match.pk])).status_code == 404
        assert "Smashers" not in client.get(reverse("core:home")).content.decode()
        page = client.get(reverse("shared:match", args=[match.share_code]))
        assert page.status_code == 200
        assert "noindex" in page.content.decode()

    @pytest.mark.parametrize("sport", ["badminton", "cricket"])
    def test_deleting_leaves_nothing_behind(self, client, me, sport):
        match = make(client, sport)
        start = ball(runs=1) if sport == "cricket" else ev("serve", "a")
        assert sync(client, match, [start]).status_code == 200
        url = reverse("api:match", args=[match.pk])
        assert client.delete(url).status_code == 204
        assert client.delete(url).status_code == 204
        assert not Match.objects.exists()
        assert not Team.objects.exists()
        assert not PlayerProfile.objects.filter(casual=True).exists()
        assert not Ball.objects.exists()

    @pytest.mark.parametrize(
        "change",
        [
            {"client_id": "nope"},
            {"sport": "chess"},
            {"a": None},
            {"a": {"name": "  "}},
            {"a": {"name": ["x"]}},
            {"a": {"name": "Shit FC"}},
            {"a": {"name": "A", "players": ["Asha", "sh1t"]}},
            {"a": {"name": "A", "players": ["x"] * 16}},
            {"rules": {"best_of": 2}},
            {"rules": {"points": "21"}},
            {"rules": []},
            {"rules": ["best_of"]},
            {"sport": "cricket"},
        ],
    )
    def test_bad_matches_are_refused(self, client, me, change):
        response = send(client, reverse("api:matches"), body() | change)
        if change == {"rules": []}:
            assert response.status_code == 201  # empty is just "the usual rules"
            return
        assert response.status_code == 400
        assert response.json()["detail"]
        assert not Match.objects.exists()

    @pytest.mark.parametrize(
        "rules",
        [
            {"overs_per_innings": 0},
            {"overs_per_innings": 10_000},
            {"overs_per_innings": "6"},
            {"overs_per_innings": True},
            {"free_hit": "yes"},
            {"tie_handling": "coin"},
            {"tie_handling": {}},
            {"wide_runs": -1},
        ],
    )
    def test_bad_cricket_rules(self, client, me, rules):
        assert send(client, reverse("api:matches"), body("cricket", rules=rules)).status_code == 400

    def test_not_even_an_object(self, client, me):
        assert send(client, reverse("api:matches"), [1]).status_code == 400


class TestSync:
    def test_a_whole_match_in_one_go(self, client, me):
        match = make(client, rules={"best_of": 1, "points": 3, "win_by": 1})
        events = [ev("serve", "a"), *(ev("rally", s) for s in "abaa")]
        response = sync(client, match, events)
        assert response.json()["status"] == "completed"
        assert response.json()["result_text"] == "Smashers won 3-1"
        match.refresh_from_db()
        assert match.winner == match.team_a
        assert ids(client, match) == [e["id"] for e in events]

    def test_undo_reopens_a_finished_match(self, client, me):
        match = make(client, rules={"best_of": 1, "points": 2, "win_by": 1})
        events = [ev("serve", "a"), ev("rally", "a"), ev("rally", "a")]
        sync(client, match, events)
        redo = ev("rally", "b")
        response = sync(client, match, [redo], after=events[1]["id"], undo=[events[2]["id"]])
        assert response.json()["status"] == "live"
        match.refresh_from_db()
        assert match.winner is None
        assert match.summary["games"][0] == {"a": 1, "b": 1, "winner": None}
        undone = MatchEvent.objects.get(pk=events[2]["id"])
        assert undone.undone_by == me

    def test_undo_everything(self, client, me):
        match = make(client)
        start = ev("serve", "a")
        sync(client, match, [start])
        assert sync(client, match, undo=[start["id"]]).json()["status"] == "scheduled"
        match.refresh_from_db()
        assert match.rules_snapshot is None

    def test_two_phones(self, client, me):
        match = make(client)
        start, mine, theirs = ev("serve", "a"), ev("rally", "a"), ev("rally", "b")
        sync(client, match, [start])
        assert sync(client, match, [mine], after=start["id"]).status_code == 200
        response = sync(client, match, [theirs], after=start["id"])
        assert response.status_code == 409
        # The refusal says how things stand, so the second phone can show it.
        assert [e["id"] for e in response.json()["match"]["events"]] == [start["id"], mine["id"]]
        # Taking over is deliberate: it names the event it removes.
        taken = sync(client, match, [theirs], after=start["id"], undo=[mine["id"]])
        assert taken.status_code == 200
        assert ids(client, match) == [start["id"], theirs["id"]]

    def test_an_undone_event_never_comes_back(self, client, me):
        match = make(client)
        start, point = ev("serve", "a"), ev("rally", "a")
        sync(client, match, [start, point])
        sync(client, match, after=start["id"], undo=[point["id"]])
        late = sync(client, match, [point], after=start["id"])
        assert late.status_code == 409
        assert ids(client, match) == [start["id"]]

    def test_a_request_that_was_held_up(self, client, me):
        """A point is sent, held up, and undone meanwhile. When it turns up, it's too late."""
        match = make(client)
        phone, start, point = uid(), ev("serve", "a"), ev("rally", "a")
        sync(client, match, [start], device=phone, number=1)
        gone = sync(client, match, after=start["id"], undo=[point["id"]], device=phone, number=3)
        assert gone.status_code == 200
        late = sync(client, match, [point], after=start["id"], device=phone, number=2)
        assert (late.status_code, late.json()["code"]) == (409, "stale")
        assert ids(client, match) == [start["id"]]
        # Another phone counts for itself.
        other = sync(client, match, [point], after=start["id"], device=uid(), number=1)
        assert other.status_code == 200
        assert sync(client, match, device="x", number=1).status_code == 400
        assert sync(client, match, device=phone, number="9").status_code == 400

    def test_one_bad_event_refuses_the_lot_and_is_named(self, client, me):
        match = make(client)
        events = [ev("serve", "a"), ev("rally", "a"), ev("serve", "b")]
        response = sync(client, match, events)
        assert response.status_code == 422
        assert response.json()["event"] == events[2]["id"]
        assert response.json()["code"] == "game_started"
        assert ids(client, match) == []

    def test_an_event_id_from_another_match(self, client, me):
        one, two = make(client), make(client)
        start = ev("serve", "a")
        sync(client, one, [start])
        assert sync(client, two, [start]).status_code == 422

    @pytest.mark.parametrize(
        "data",
        [
            [],
            {"events": "x"},
            {"events": [1]},
            {"events": [{"kind": "serve"}]},
            {"events": [{"id": 5}]},
            {"undo": [5]},
            {"after": 7},
            {"after": "x"},
            {"undo": {}},
        ],
    )
    def test_nonsense(self, client, me, data):
        match = make(client)
        response = send(client, reverse("api:sync", args=[match.pk]), data)
        assert response.status_code == (200 if data == [] else 400)

    def test_every_shared_match_ends_as_the_engine_says(self, client, me):
        """A few of the matches both engines are tested on, through the API."""
        cases = json.loads(make_vectors.FILE.read_text())["matches"][::19]
        for case in cases:
            match = make(client, case["sport"], rules=case["rules"])
            events = [e | {"id": uid()} for e in case["events"]]
            half = len(events) // 2
            sync(client, match, events[:half])
            last = events[half - 1]["id"] if half else None
            assert sync(client, match, events[half:], after=last).status_code == 200
            match.refresh_from_db()
            assert match.summary == case["state"]
            page = client.get(reverse("shared:match", args=[match.share_code]))
            assert page.status_code == 200

    def test_too_many_at_once(self, client, me):
        match = make(client)
        assert sync(client, match, [ev("rally", "a")] * 601).status_code == 413


class TestCricketSync:
    def test_an_over_and_an_undo(self, client, me):
        match = make(client, "cricket")
        balls = [
            ball(runs=4, boundary=True),
            ball(wicket={"kind": "bowled", "player_out": "a1", "fielders": []}),
        ]
        assert sync(client, match, balls).status_code == 200
        match.refresh_from_db()
        summary = match.innings.get().summary
        assert (summary.runs, summary.wickets) == (4, 1)
        back = client.get(reverse("api:match", args=[match.pk])).json()
        assert back["a"]["players"] == ["Arun", "Bala", "Chitra"]
        assert back["toss"] == {"side": "a", "decision": "bat"}
        assert back["events"][1]["wicket"]["player_out"] == "a1"
        # What comes back can be sent as it is.
        assert sync(client, match, back["events"]).status_code == 200
        assert match.balls.count() == 2

        single = ball(runs=1)
        undo = [balls[1]["id"]]
        response = sync(client, match, [single], after=balls[0]["id"], undo=undo)
        assert response.status_code == 200
        match.refresh_from_db()
        assert match.innings.get().summary.runs == 5
        assert match.ball_edits.get().action == "undo"

    def test_every_kind_of_event(self, client, me):
        match = make(client, "cricket", rules={"overs_per_innings": 2})
        retire = {
            "id": uid(),
            "kind": "retirement",
            "wicket": {"kind": "retired_not_out", "player_out": "a1", "fielders": []},
        }
        penalty = {"id": uid(), "kind": "penalty", "penalty_runs": 5, "penalty_to": "batting"}
        events = [ball(runs=1), retire, ball("a3", "a2"), penalty]
        response = sync(client, match, events)
        assert response.status_code == 200, response.content
        match.refresh_from_db()
        assert match.innings.get().summary.runs == 6
        kinds = [e["kind"] for e in client.get(f"/api/v1/matches/{match.pk}/").json()["events"]]
        assert kinds == ["delivery", "retirement", "delivery", "penalty"]

    def test_the_engine_refuses_the_wrong_batter(self, client, me):
        match = make(client, "cricket")
        good, bad = ball(runs=1), ball("a3", "a2")  # a1 is still in
        response = sync(client, match, [good, bad])
        assert response.status_code == 422
        assert response.json()["event"] == bad["id"]
        assert not match.balls.exists()

    @pytest.mark.parametrize(
        "change",
        [
            {"striker": "a9"},
            {"striker": 5},
            {"striker": []},
            {"runs": "lots"},
            {"runs": 99},
            {"runs": -1},
            {"wicket": "out"},
            {"wicket": {"kind": "nope", "player_out": "a1"}},
            {"wicket": {"kind": "caught", "player_out": "a1", "fielders": "b1"}},
            {"kind": "nope"},
            {"extra": 5},
        ],
    )
    def test_balls_that_make_no_sense(self, client, me, change):
        match = make(client, "cricket")
        assert sync(client, match, [ball() | change]).status_code in (400, 422)
        assert not match.balls.exists()

    def play_a_tie(self, client, match):
        first = [ball(bowler="b1") for _ in range(6)]
        second = [ball("b1", "b2", "a1") for _ in range(6)]
        return sync(client, match, first + second), second[-1]["id"]

    def test_bowl_out(self, client, me):
        rules = {"overs_per_innings": 1, "tie_handling": "bowl_out"}
        match = make(client, "cricket", rules=rules)
        response, last = self.play_a_tie(client, match)
        assert "bowl-out" in response.json()["result_text"]
        response = sync(client, match, after=last, close={"kind": "bowl_out", "side": "b"})
        assert response.json()["status"] == "completed"
        assert response.json()["result_text"] == "Lobbers won the bowl-out"
        detail = client.get(reverse("api:match", args=[match.pk])).json()
        assert detail["close"] == {"kind": "bowl_out", "side": "b"}
        # Undoing the last ball forgets the bowl-out too.
        before = match.balls.order_by("-seq")[1].pk
        response = sync(client, match, after=str(before), undo=[last])
        assert response.json()["status"] == "live"

    def test_calling_it_off_and_changing_your_mind(self, client, me):
        match = make(client, "cricket")
        one = ball(runs=1)
        sync(client, match, [one])
        off = sync(client, match, after=one["id"], close={"kind": "abandon"})
        assert off.json()["status"] == "abandoned"
        back = sync(client, match, after=one["id"], close=None)
        assert back.json()["status"] == "live"
        assert sync(client, match, after=one["id"], close={"kind": "x"}).status_code == 400


class TestTournamentMatches:
    def fixture(self, sport="cricket", **rules):
        t = make_tournament(overs_per_innings=1, players_per_side=3, **rules)
        t.sport, t.status = sport, "live"
        t.save()
        sides = [make_team(name, players=3) for name in ("Kings", "Queens")]
        for team, squad in sides:
            Registration.objects.create(tournament=t, team=team, status="approved").squad.set(squad)
        group = make_group(t, [team for team, _ in sides])
        match = Match.objects.create(
            tournament=t,
            sport=sport,
            team_a=sides[0][0],
            team_b=sides[1][0],
            group=group,
            stage=group.stage,
        )
        return match, sides

    def test_setting_up_and_scoring_cricket(self, client, me):
        match, sides = self.fixture()
        assert client.get(reverse("api:match", args=[match.pk])).status_code == 403
        services_scorer(match, me)
        detail = client.get(reverse("api:match", args=[match.pk])).json()
        assert detail["toss"] is None
        assert len(detail["a"]["pool"]) == 3
        assert sync(client, match, [ball()]).status_code == 422  # no toss yet
        setup = {
            "a": [p.pk for p in sides[0][1]],
            "b": [p.pk for p in sides[1][1]],
            "toss": "b",
            "decision": "bowl",
        }
        url = reverse("api:setup", args=[match.pk])
        assert send(client, url, setup | {"a": [1, "x"]}).status_code == 400
        assert send(client, url, setup | {"a": setup["b"]}).status_code == 422
        assert not match.squad.exists()  # a refused setup leaves nothing half done
        detail = send(client, url, setup).json()
        assert detail["toss"] == {"side": "b", "decision": "bowl"}
        assert detail["a"]["players"] == [p.display_name for p in sides[0][1]]
        assert send(client, url, setup).status_code == 409
        assert sync(client, match, [ball(runs=2)]).status_code == 200

    def test_the_web_scorer_and_the_app_share_one_log(self, client, me):
        match, sides = self.fixture()
        services_scorer(match, me)
        for team, squad in sides:
            services.select_squad(match, team.pk, [p.pk for p in squad])
        services.start_match(match, toss_winner_id=sides[0][0].pk, decision="bat")
        web = Scorer(Match.objects.get(pk=match.pk))
        first = web.ball(1).ball
        # The app never saw the web scorer's ball.
        assert sync(client, match, [ball()]).status_code == 409
        assert sync(client, match, [ball("a2", "a1")], after=str(first.pk)).status_code == 200

    def test_a_badminton_league(self, client, me):
        match, _ = self.fixture("badminton", sport_rules={"best_of": 1, "points": 5})
        services_scorer(match, me)
        rules = client.get(reverse("api:match", args=[match.pk])).json()["rules"]
        assert (rules["best_of"], rules["points"], rules["cap"]) == (1, 5, 30)
        sync(client, match, [ev("serve", "a"), *(ev("rally", s) for s in "bbabbb")])
        rows = list(match.group.standings.order_by("position"))
        assert [(r.team.name, r.points, r.score_for, r.sets_for) for r in rows] == [
            ("Queens", 2, 5, 1),
            ("Kings", 0, 1, 0),
        ]
        assert client.get(reverse("public:live", args=[match.pk])).status_code == 200

    def test_a_football_knockout_needs_a_winner(self, client, me):
        match, _ = self.fixture("football")
        final = Stage.objects.create(
            tournament=match.tournament, kind=Stage.Kind.FINAL, name="Final", order=2
        )
        match.stage, match.group = final, None
        match.save()
        services_scorer(match, me)
        halves = [ev("start"), ev("end", at=9), ev("start", at=10), ev("end", at=19)]
        assert sync(client, match, halves).json()["status"] == "live"
        match.refresh_from_db()
        assert match.summary["phase"] == "shootout"

    def test_a_quick_match_ending_cannot_close_a_tournament_match(self, client, me):
        match, sides = self.fixture()
        services_scorer(match, me)
        for team, squad in sides:
            services.select_squad(match, team.pk, [p.pk for p in squad])
        services.start_match(match, toss_winner_id=sides[0][0].pk, decision="bat")
        sync(client, match, close={"kind": "abandon"})
        match.refresh_from_db()
        assert match.status == "live"


class TestNames:
    def test_a_name_put_right(self, client, me):
        match = make(client, "cricket")
        first = body("cricket")
        sync(client, match, [ball(runs=1)])
        url = f"/api/v1/matches/{match.pk}/names/"
        players = [f"New {i}" for i in range(len(first["a"]["players"]))]
        new = {"a": {"name": " Kings  XI ", "players": players}, "b": first["b"]}
        version = Match.objects.get(pk=match.pk).version
        assert send(client, url, new).status_code == 204
        got = client.get(f"/api/v1/matches/{match.pk}/").json()
        assert (got["a"]["name"], got["a"]["players"]) == ("Kings XI", players)
        assert len(got["events"]) == 1
        assert Match.objects.get(pk=match.pk).version > version  # open pages update

    def test_the_result_has_the_new_name(self, client, me):
        match = make(client)
        sync(client, match, [ev("walkover", "b")])
        new = {"a": {"name": "Asha"}, "b": {"name": "Ravi"}}
        assert send(client, f"/api/v1/matches/{match.pk}/names/", new).status_code == 204
        match.refresh_from_db()
        assert match.result_text == "Asha won by walkover"

    def test_nobody_is_added_or_left_out(self, client, me):
        match = make(client, "cricket")
        new = {"a": {"name": "K", "players": ["One", "Two"]}, "b": body("cricket")["b"]}
        assert send(client, f"/api/v1/matches/{match.pk}/names/", new).status_code == 422
        assert send(client, f"/api/v1/matches/{match.pk}/names/", []).status_code == 422


def services_scorer(match, someone):
    match.scorers.create(user=someone)


class TestReports:
    def report(self, client, match):
        url = reverse("shared:report", args=[match.share_code])
        return client.post(url, {"reason": "rude name"})

    def test_three_people_hide_it(self, client, me):
        match = make(client)
        client.logout()
        for _ in range(4):  # one person without an account can't take it down
            assert self.report(client, match).status_code == 302
        link = reverse("shared:match", args=[match.share_code])
        assert client.get(link).status_code == 200
        for _ in range(3):
            client.force_login(user())
            self.report(client, match)
        assert client.get(link).status_code == 404
        client.force_login(me)
        assert sync(client, match, [ev("serve", "a")]).status_code == 403


def test_the_live_feed_knows_every_sport(client):
    match = make_match(make_team("Kings"), make_team("Queens"), sport="cricket")
    Match.objects.filter(pk=match.pk).update(sport="football")
    match.refresh_from_db()
    from matches.sync import sync as sync_match

    events = [ev("start", at=1000), ev("goal", "a", at=70_000, name="Arun")]
    sync_match(match, after=None, events=events, undo=[], by=None)
    assert client.get(reverse("api:live")).json() == {"matches": []}  # the landing page's feed
    card = client.get(reverse("api:live") + "?sports=all").json()["matches"][0]
    assert (card["sport"], card["label"]) == ("football", "1st half")
    assert [s["score"] for s in card["sides"]] == [1, 0]
    assert card["clock"] == {"start": 1000, "base": 0, "length": 45}
    home = client.get(reverse("core:home")).content.decode()
    assert "Arun" in home


def test_sent_twice_at_once_makes_one_match(client, me, monkeypatch):
    """Both requests look before either has made it; the database lets only one through."""
    data = body()
    first = send(client, "/api/v1/matches/", data).json()
    looked = []
    really = quick._made_before

    def too_early(user, client_id):
        looked.append(client_id)
        return None if len(looked) == 1 else really(user, client_id)

    monkeypatch.setattr(quick, "_made_before", too_early)
    again = send(client, "/api/v1/matches/", data)
    assert (again.status_code, again.json()["id"]) == (200, first["id"])
    assert Team.objects.count() == 2
