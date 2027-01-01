"""Rebuild vectors.json: matches the Python and TypeScript engines must agree on.

    .venv/bin/python -m sports.tests.make_vectors

Run it after a deliberate change to an engine, then make the TypeScript one agree
(`npm test` in mobile/).
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from sports import SPORTS, SportError, replay
from sports.base import clean_name
from sports.presets import PRESETS
from sports.words import result_text, score_text

#: Names as typed: long, in Tamil, with emoji, cut in half, back to front.
NAMES = [
    *["  Arun ", "Arun Kumar", "Arun  Kumar", "", " ", "கார்த்திக்", "க்\u200dஷ", "🏏🏏🏏🏏🏏🏏🏏"],
    *["Arun\ud83c", "\udfcf", "Ar\x00un\n", "\u202enurA", "a👩\u200d👧b"],
]

FILE = Path(__file__).with_name("vectors.json")

RALLY_RULES = {
    "badminton": [{}, {"points": 15, "cap": 21}, {"best_of": 1, "points": 5, "cap": None}],
    "pickleball": [
        {},
        {"doubles": False, "points": 5},
        {"side_out": False, "points": 15, "win_by": 1, "best_of": 1},
    ],
    "volleyball": [{"points": 7, "last_points": 5}, {"best_of": 5, "points": 4, "last_points": 3}],
}
FOOTBALL_RULES = [
    {},
    {"minutes": 10, "needs_winner": True},
    {"periods": 4, "minutes": 8, "extra_minutes": 3, "needs_winner": True, "kicks": 3},
    {"periods": 1, "minutes": 20},
]


def _rally_event(rng: random.Random, state: dict, bias: float) -> dict:
    if state["phase"] == "ready" or (state["fresh"] and rng.random() < 0.1):
        return {"kind": "serve", "side": rng.choice("ab")}
    if rng.random() < 0.002:
        return {"kind": rng.choice(["retire", "abandon"]), "side": rng.choice("ab")}
    return {"kind": "rally", "side": "a" if rng.random() < bias else "b"}


def _football_event(rng: random.Random, state: dict) -> dict:
    phase, side = state["phase"], rng.choice("ab")
    if phase in ("ready", "break"):
        return {"kind": "start"}
    if phase == "shootout":
        return {
            "kind": "kick",
            "side": state["next_kick"] or side,
            "scored": rng.random() < 0.7,
        }
    roll = rng.random()
    if roll < 0.35:
        return {"kind": "end"}
    if roll < 0.7:
        return {
            "kind": "goal",
            "side": side,
            "own": rng.random() < 0.1,
            "penalty": rng.random() < 0.1,
            "name": rng.choice(["", "Arun"]),
            "player": rng.choice([None, 7]),
        }
    return {"kind": "card", "side": side, "card": rng.choice(["yellow", "red"]), "name": "Vik"}


def _play(rng: random.Random, sport: str, rules: dict) -> list[dict]:
    events: list[dict] = []
    now = 1_790_000_000_000
    bias = rng.uniform(0.35, 0.65)
    stop = rng.choice([10_000, 10_000, rng.randint(1, 40)])  # some are left unfinished
    while len(events) < stop:
        state = replay(sport, rules, events)
        if state["phase"] == "done":
            break
        now += rng.randint(1_000, 400_000)
        event = (
            _football_event(rng, state) if sport == "football" else _rally_event(rng, state, bias)
        )
        events.append(event | {"at": now})
    return events


def _refused(sport: str, rules: dict, events: list) -> dict:
    try:
        replay(sport, rules, events)
    except SportError as exc:
        return {"sport": sport, "rules": rules, "events": events, "error": exc.code}
    raise AssertionError(f"allowed: {sport} {rules} {events}")


def _refusals() -> list[dict]:
    serve = {"kind": "serve", "side": "a", "at": 1}
    rally = {"kind": "rally", "side": "a", "at": 2}
    start = {"kind": "start", "at": 1}
    end = {"kind": "end", "at": 2}
    goal = {"kind": "goal", "side": "a", "at": 2}
    kick = {"kind": "kick", "side": "a", "scored": True, "at": 3}
    shootout = {"periods": 1, "needs_winner": True}
    return [
        _refused("chess", {}, []),
        _refused("badminton", {}, [rally]),
        _refused("badminton", {}, [serve, rally, serve]),
        _refused("badminton", {}, [serve, {"kind": "walkover", "side": "b", "at": 2}]),
        _refused("badminton", {}, [{"kind": "retire", "side": "b", "at": 2}]),
        _refused("badminton", {"best_of": 1, "points": 1, "win_by": 1}, [serve, rally, rally]),
        _refused("badminton", {}, [goal]),
        _refused("badminton", {}, [{"kind": "serve", "side": "c", "at": 1}]),
        _refused("badminton", {}, [{"kind": "serve", "side": "a"}]),
        _refused("badminton", {}, [{"kind": "serve", "side": "a", "at": 1.5}]),
        _refused("badminton", {}, [{"kind": "serve", "side": "a", "at": -1}]),
        _refused("badminton", {}, [None]),
        _refused("badminton", {"best_of": 2}, []),
        _refused("badminton", {"cap": 15}, []),
        _refused("badminton", {"cap": 0}, []),
        _refused("badminton", {"points": 0}, []),
        _refused("badminton", {"points": True}, []),
        _refused("badminton", {"doubles": 1}, []),
        _refused("badminton", {"minutes": 10}, []),
        _refused("football", {}, [goal]),
        _refused("football", {}, [end]),
        _refused("football", {}, [start, start]),
        _refused("football", {}, [start, kick]),
        _refused("football", {}, [start, rally]),
        _refused("football", {}, [start, {"kind": "card", "side": "a", "card": "blue", "at": 2}]),
        _refused("football", shootout, [start, end, goal]),
        _refused("football", shootout, [start, end, kick, kick]),
        _refused("football", shootout, [start, end, {"kind": "kick", "side": "a", "at": 3}]),
    ]


def _match(sport: str, rules: dict, events: list[dict]) -> dict:
    state = replay(sport, rules, events)
    done = state["phase"] == "done"
    return {
        "sport": sport,
        "rules": rules,
        "events": events,
        "state": state,
        "score": score_text(sport, state),
        "result": result_text(sport, state, {"a": "Kings", "b": "Queens"}) if done else "",
    }


def build() -> dict:
    rng = random.Random(2026)
    matches = []
    for sport in SPORTS:
        for rules in FOOTBALL_RULES if sport == "football" else RALLY_RULES[sport]:
            for _ in range(12):
                matches.append(_match(sport, rules, _play(rng, sport, rules)))
    for sport in SPORTS:
        matches.append(_match(sport, {}, [{"kind": "walkover", "side": "a", "at": 5}]))
    presets = {s: [{"label": t, "rules": r} for t, r in ways] for s, ways in PRESETS.items()}
    return {
        "defaults": SPORTS,
        "presets": presets,
        "matches": matches,
        "refused": _refusals(),
        "names": [[name, clean_name(name, 6)] for name in NAMES],
    }


if __name__ == "__main__":
    FILE.write_text(json.dumps(build(), separators=(",", ":")) + "\n")
    print(f"{FILE}: {FILE.stat().st_size // 1024} KB")
