"""The rules, checked against scores worked out by hand, plus what must hold for any match."""

from __future__ import annotations

import json

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from sports import SPORTS, SportError, clean_event, clean_rules, replay
from sports.presets import PRESETS, differences, in_words, preset_of
from sports.tables import Result, table

from . import make_vectors

MIN = 60_000


def serve(side="a"):
    return {"kind": "serve", "side": side, "at": 0}


def rallies(text: str) -> list[dict]:
    """'aab' -> three rallies, won by a, a and b."""
    return [{"kind": "rally", "side": s, "at": 0} for s in text]


def play(sport, text, first="a", **rules):
    return replay(sport, rules, [serve(first), *rallies(text)])


def scores(state):
    return [(g["a"], g["b"]) for g in state["games"]]


class TestBadminton:
    def test_game_to_21_and_the_winner_serves_next(self):
        s = play("badminton", "b" * 21)
        assert scores(s) == [(0, 21), (0, 0)]
        assert (s["won"], s["server"], s["ends"]) == ({"a": 0, "b": 1}, "b", 1)

    def test_win_by_two_until_the_cap(self):
        level = "ab" * 20
        assert play("badminton", level + "a")["won"] == {"a": 0, "b": 0}
        assert play("badminton", level + "aa")["won"] == {"a": 1, "b": 0}
        at_29 = play("badminton", "ab" * 29)
        assert at_29["game_point"] == ["a", "b"]
        assert scores(play("badminton", "ab" * 29 + "a"))[0] == (30, 29)

    def test_the_2027_scoring(self):
        new = {"points": 15, "cap": 21}
        assert play("badminton", "a" * 15, **new)["won"]["a"] == 1
        assert play("badminton", "ab" * 14 + "a", **new)["won"]["a"] == 0
        assert scores(play("badminton", "ab" * 20 + "a", **new))[0] == (21, 20)

    def test_two_games_win_it(self):
        s = play("badminton", "a" * 42)
        assert (s["phase"], s["winner"], s["how"]) == ("done", "a", "normal")
        assert scores(s) == [(21, 0), (21, 0)]
        assert s["server"] is None

    def test_match_point_and_serving_side(self):
        s = play("badminton", "a" * 41)
        assert s["game_point"] == s["match_point"] == ["a"]
        assert s["serve_from"] == "right"  # 20 is even
        assert play("badminton", "a")["serve_from"] == "left"

    def test_ends_change_half_way_through_the_last_game(self):
        before = play("badminton", "a" * 21 + "b" * 21 + "a" * 10)
        after = play("badminton", "a" * 21 + "b" * 21 + "a" * 11)
        assert (before["ends"], after["ends"]) == (2, 3)
        later = play("badminton", "a" * 21 + "b" * 21 + "a" * 11 + "b" * 11)
        assert later["ends"] == 3

    def test_retiring_and_walkovers(self):
        gone = {"kind": "retire", "side": "a", "at": 0}
        s = replay("badminton", {}, [serve(), *rallies("aaa"), gone])
        assert (s["winner"], s["how"], scores(s)) == ("b", "retired", [(3, 0)])
        s = replay("badminton", {}, [{"kind": "walkover", "side": "a", "at": 0}])
        assert (s["winner"], s["how"]) == ("b", "walkover")
        s = replay("badminton", {}, [serve(), {"kind": "abandon", "at": 0}])
        assert (s["phase"], s["winner"], s["how"]) == ("done", None, "abandoned")

    def test_changing_the_first_server(self):
        assert replay("badminton", {}, [serve("a"), serve("b")])["server"] == "b"
        with pytest.raises(SportError) as e:
            replay("badminton", {}, [serve(), *rallies("a"), serve("b")])
        assert e.value.code == "game_started"


class TestPickleball:
    def test_doubles_serve_order(self):
        """0-0-2: the first side gets one server, then each side gets two."""
        seen = []
        for n in range(6):
            s = play("pickleball", "bababa"[:n])
            seen.append((s["server"], s["server_no"], scores(s)[-1]))
        assert seen[:4] == [
            ("a", 2, (0, 0)),
            ("b", 1, (0, 0)),  # a lost the rally: side out, and no point
            ("b", 2, (0, 0)),  # b's first server lost one
            ("b", 2, (0, 1)),  # b's second server won one
        ]
        assert seen[4] == ("a", 1, (0, 1))

    def test_only_the_serving_side_scores(self):
        s = play("pickleball", "b" * 11)
        assert scores(s) == [(0, 10)]  # the first rally only won the serve
        assert s["game_point"] == ["b"]
        s = play("pickleball", "b" * 11 + "a")
        assert s["game_point"] == ["b"]

    def test_the_other_side_serves_first_in_the_next_game(self):
        s = play("pickleball", "a" * 11)
        assert (s["server"], s["server_no"]) == ("b", 2)

    def test_singles_has_one_server(self):
        s = play("pickleball", "b", doubles=False)
        assert (s["server"], s["server_no"], s["serve_from"]) == ("b", None, "right")

    def test_rally_scoring(self):
        s = play("pickleball", "b" * 11, side_out=False)
        assert s["won"] == {"a": 0, "b": 1}
        assert s["server_no"] is None


class TestVolleyball:
    def test_the_deciding_set_goes_to_15(self):
        s = play("volleyball", "a" * 25 + "b" * 25 + "a" * 14)
        assert s["match_point"] == ["a"]
        s = play("volleyball", "a" * 25 + "b" * 25 + "a" * 15)
        assert (s["winner"], scores(s)) == ("a", [(25, 0), (0, 25), (15, 0)])

    def test_no_cap(self):
        assert scores(play("volleyball", "ab" * 40 + "aa"))[0] == (42, 40)

    def test_first_serve_alternates_and_the_toss_can_change_it(self):
        assert play("volleyball", "a" * 25)["server"] == "b"
        s = replay("volleyball", {}, [serve(), *rallies("a" * 25), serve("a")])
        assert s["server"] == "a"

    def test_best_of_five(self):
        s = play("volleyball", ("a" * 25 + "b" * 25) * 2 + "b" * 15, best_of=5)
        assert (s["winner"], s["won"]) == ("b", {"a": 2, "b": 3})


def ev(kind, minute=0.0, **data):
    return {"kind": kind, "at": int(minute * MIN), **data}


class TestFootball:
    def test_minutes(self):
        s = replay(
            "football",
            {},
            [
                ev("start", 100),
                ev("goal", 100.5, side="a", name=" Arun "),
                ev("goal", 146.5, side="b", own=True),
                ev("end", 148),
                ev("start", 163),
                ev("card", 173, side="a", card="red", name="Vik"),
            ],
        )
        assert [g["minute"] for g in s["goals"]] == ["1", "45+2"]
        assert s["goals"][0]["name"] == "Arun"
        assert s["goals"][1]["own"] is True
        assert s["cards"][0]["minute"] == "56"
        assert (s["score"], s["period"]) == ({"a": 1, "b": 1}, 2)

    def test_a_clock_that_went_backwards_reads_as_the_first_minute(self):
        s = replay("football", {}, [ev("start", 100), ev("goal", 90, side="a")])
        assert s["goals"][0]["minute"] == "1"

    def test_draws_stand_unless_someone_must_win(self):
        halves = [ev("start"), ev("end", 45), ev("start", 60), ev("end", 105)]
        s = replay("football", {}, halves)
        assert (s["phase"], s["winner"], s["how"]) == ("done", None, "normal")
        assert replay("football", {"needs_winner": True}, halves)["phase"] == "shootout"
        with_extra = {"needs_winner": True, "extra_minutes": 15}
        assert replay("football", with_extra, halves)["phase"] == "break"

    def test_extra_time(self):
        rules = {"needs_winner": True, "extra_minutes": 15}
        events = [ev("start"), ev("end", 45), ev("start", 60), ev("end", 105)]
        events += [ev("start", 110), ev("goal", 112.5, side="b"), ev("end", 125)]
        s = replay("football", rules, events)
        assert (s["phase"], s["goals"][0]["minute"]) == ("break", "93")
        s = replay("football", rules, [*events, ev("start", 126), ev("end", 141)])
        assert (s["winner"], s["how"]) == ("b", "extra_time")

    def shootout(self, text, **rules):
        """'a1b0' -> a scores, b misses."""
        kicks = [
            ev("kick", side=text[i], scored=text[i + 1] == "1") for i in range(0, len(text), 2)
        ]
        return replay(
            "football",
            {"periods": 1, "needs_winner": True} | rules,
            [ev("start"), ev("end", 45), *kicks],
        )

    def test_a_shootout_stops_when_it_is_decided(self):
        assert self.shootout("a1b0a1b0")["phase"] == "shootout"
        assert self.shootout("a1b0a1b0a1")["phase"] == "shootout"  # b can still reach 3
        s = self.shootout("a1b0a1b0a1b0")
        assert (s["winner"], s["how"], s["next_kick"]) == ("a", "penalties", None)

    def test_sudden_death(self):
        five_each = "a1b1" * 5
        assert self.shootout(five_each)["phase"] == "shootout"
        assert self.shootout(five_each + "a1")["phase"] == "shootout"
        assert self.shootout(five_each + "a1b0")["winner"] == "a"
        assert self.shootout(five_each + "a0b1")["winner"] == "b"


@pytest.mark.parametrize(
    ("sport", "events"),
    [
        ("badminton", [serve(), {"kind": "goal", "side": "a", "at": 0}]),
        ("football", [{"kind": "rally", "side": "a", "at": 0}]),
    ],
)
def test_one_sports_events_mean_nothing_in_another(sport, events):
    with pytest.raises(SportError, match="can't happen in this sport"):
        replay(sport, {}, events)


@pytest.mark.parametrize(
    ("sport", "rules", "preset", "words"),
    [
        ("football", {"periods": 2, "minutes": 30}, "2 \u00d7 30 min", "2 \u00d7 30 min"),
        ("football", {"periods": 2, "minutes": 7}, None, "2 \u00d7 7 min"),
        ("badminton", {"best_of": 5, "points": 9, "cap": 9}, None, "Best of 5 to 9, singles"),
        (
            "badminton",
            {"best_of": 5, "points": 9, "doubles": False},
            None,
            "Best of 5 to 9, singles",
        ),
        ("volleyball", {"best_of": 1, "points": 9}, None, "Best of 1 to 9"),
    ],
)
def test_rules_in_words(sport, rules, preset, words):
    i = preset_of(sport, rules)
    assert (None if i is None else PRESETS[sport][i][0]) == preset
    assert in_words(sport, rules) == words
    changed = differences(sport, rules)
    assert clean_rules(sport, changed) == clean_rules(sport, rules)
    assert all(SPORTS[sport][k] != v for k, v in changed.items())


class TestTables:
    def rank(self, results, teams=(1, 2, 3)):
        return table(teams, results, win=2, draw=1, no_result=1, loss=0)

    def test_points_then_head_to_head_then_difference(self):
        rows = self.rank(
            [
                Result(1, 2, winner=2, sets=(1, 2), score=(50, 55)),
                Result(1, 3, winner=1, sets=(2, 0), score=(42, 10)),
                Result(2, 3, winner=3, sets=(0, 2), score=(20, 42)),
            ]
        )
        # All level on points and on head-to-head, so games decide it.
        assert [(r.team, r.points) for r in rows] == [(1, 2), (3, 2), (2, 2)]
        assert rows[0].sets_for - rows[0].sets_against == 1

    def test_head_to_head_waits_until_everyone_level_has_met(self):
        rows = self.rank(
            [
                Result(1, 2, winner=1, score=(1, 0)),
                Result(3, 4, winner=3, score=(9, 0)),
            ],
            teams=(1, 2, 3, 4),
        )
        assert [r.team for r in rows] == [3, 1, 2, 4]  # 1 and 3 haven't met: difference

    def test_head_to_head_between_two(self):
        rows = self.rank(
            [
                Result(1, 2, winner=2, score=(0, 1)),
                Result(1, 3, winner=1, score=(9, 0)),
                Result(2, 3, winner=3, score=(0, 1)),
                Result(3, 4, winner=4, score=(0, 1)),
                Result(4, 1, winner=None, score=(1, 1)),
            ],
            teams=(1, 2, 3, 4),
        )
        # 1 and 4 drew, so goals split them. 3 beat 2, which counts before 3's nine conceded.
        assert [(r.team, r.points) for r in rows] == [(1, 3), (4, 3), (3, 2), (2, 2)]

    def test_draws_no_results_and_teams_yet_to_play(self):
        rows = self.rank(
            [Result(1, 2, winner=None, score=(1, 1)), Result(1, 2, winner=None, counted=False)]
        )
        by_team = {r.team: r for r in rows}
        assert (by_team[1].drawn, by_team[1].no_result, by_team[1].points) == (1, 1, 2)
        assert by_team[3].played == 0


# --- What must hold for any match ------------------------------------------------------------


@settings(max_examples=150, deadline=None)
@given(
    sport=st.sampled_from(["badminton", "pickleball", "volleyball"]),
    points=st.integers(1, 12),
    best_of=st.sampled_from([1, 3, 5]),
    win_by=st.integers(1, 2),
    cap=st.one_of(st.none(), st.integers(0, 4)),
    side_out=st.booleans(),
    doubles=st.booleans(),
    text=st.text("ab", max_size=150),
)
def test_rally_matches_make_sense(sport, points, best_of, win_by, cap, side_out, doubles, text):
    rules = {
        "points": points,
        "best_of": best_of,
        "win_by": win_by,
        "cap": None if cap is None else points + cap,
        "side_out": side_out,
        "doubles": doubles,
    }
    events = [serve()]
    before = replay(sport, rules, events)
    for event in rallies(text):
        after = replay(sport, rules, [*events, event])
        events.append(event)
        side = event["side"]
        # The scoreboard's warnings came true, or weren't there.
        won_game = after["won"][side] > before["won"][side]
        assert won_game == (side in before["game_point"])
        assert (after["phase"] == "done") == (side in before["match_point"])
        assert (
            after["won"]["b" if side == "a" else "a"] == before["won"]["b" if side == "a" else "a"]
        )
        for game in after["games"]:
            if game["winner"]:
                high, low = max(game["a"], game["b"]), min(game["a"], game["b"])
                assert high - low >= win_by or high == rules["cap"]
        if after["phase"] == "done":
            assert after["won"][after["winner"]] == best_of // 2 + 1
            break
        before = after


def test_vectors_are_up_to_date():
    """vectors.json is what the engines say now. If this fails after a deliberate change, run
    `python -m sports.tests.make_vectors`."""
    saved = json.loads(make_vectors.FILE.read_text())
    assert saved == json.loads(json.dumps(make_vectors.build()))


def test_events_keep_only_what_the_engines_know():
    event = {"kind": "goal", "side": "a", "at": 5, "name": "x" * 99, "player": -1, "evil": "<b>"}
    assert clean_event("football", event) == {
        "kind": "goal",
        "side": "a",
        "own": False,
        "penalty": False,
        "name": "x" * 40,
        "player": None,
        "at": 5,
    }


@pytest.mark.parametrize("sport", SPORTS)
def test_default_rules_are_playable(sport):
    assert clean_rules(sport, None) == SPORTS[sport]
