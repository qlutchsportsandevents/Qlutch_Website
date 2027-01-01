"""What anyone can see about a match in any sport but cricket: one screen, built from the
match's stored `summary` (so showing it costs no replay)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import sports
from core.models import Sport

from . import sport_io
from .models import Match


@dataclass
class Side:
    name: str
    #: The figure that matters now: points in this game, goals, or games won at the end.
    score: int = 0
    #: Games won. None in football.
    won: int | None = None
    serving: bool = False
    #: "2nd server", "from the right".
    serve_note: str = ""
    winner: bool = False


@dataclass
class SportScreen:
    match: Match
    stage: str  # "scheduled" | "live" | "result"
    label: str = ""
    sides: list[Side] = field(default_factory=list)
    #: Every game so far as [a, b, winner].
    games: list[dict[str, Any]] = field(default_factory=list)
    #: "Match point: Smashers"
    note: str = ""
    #: Football: {"start": ms, "base": minutes before, "length": minutes} while it runs.
    clock: dict[str, int] | None = None
    #: Football: goals and cards in the order they happened.
    timeline: list[dict[str, Any]] = field(default_factory=list)
    kicks: list[dict[str, Any]] = field(default_factory=list)


GAME_WORD = {Sport.VOLLEYBALL: "Set"}
PERIOD_NAMES = {
    1: ("Full time",),
    2: ("1st half", "2nd half"),
    4: ("1st quarter", "2nd quarter", "3rd quarter", "4th quarter"),
}


def period_name(rules: dict, period: int) -> str:
    if period > rules["periods"]:
        return f"Extra time, {'1st' if period == rules['periods'] + 1 else '2nd'} half"
    return "Playing" if rules["periods"] == 1 else PERIOD_NAMES[rules["periods"]][period - 1]


def _break_name(rules: dict, period: int) -> str:
    if period >= rules["periods"]:
        return "Before extra time" if period == rules["periods"] else "Extra time break"
    return "Half-time" if period * 2 == rules["periods"] else "Break"


def _football(screen: SportScreen, rules: dict, state: dict) -> None:
    for side, key in zip(screen.sides, "ab", strict=True):
        side.score = state["score"][key]
    phase, period = state["phase"], state["period"]
    if phase == "playing":
        screen.label = period_name(rules, period)
        base = sum(sports.football.period_length(rules, p) for p in range(1, period))
        screen.clock = {
            "start": state["started_at"],
            "base": base,
            "length": sports.football.period_length(rules, period),
        }
    elif phase == "break":
        screen.label = _break_name(rules, period)
    elif phase == "shootout":
        screen.label = "Penalties"
    names = {"a": screen.sides[0].name, "b": screen.sides[1].name}
    events = [{"what": "goal", **g} for g in state["goals"]]
    events += [{"what": c["card"], **c} for c in state["cards"]]

    def when(event):
        head, _, extra = event["minute"].partition("+")
        return event["period"], int(head), int(extra or 0)

    screen.timeline = [e | {"team": names[e["side"]]} for e in sorted(events, key=when)]
    if state["first_kick"]:
        screen.kicks = [
            {"team": names[s], "kicks": state["kicks"][s], "scored": sum(state["kicks"][s])}
            for s in "ab"
        ]


def _rally(screen: SportScreen, rules: dict, state: dict) -> None:
    word = GAME_WORD.get(screen.match.sport, "Game")
    single = rules["best_of"] == 1
    current = state["games"][-1]
    for side, key in zip(screen.sides, "ab", strict=True):
        side.won = None if single else state["won"][key]
        done = screen.stage == "result" and not single
        side.score = state["won"][key] if done else current[key]
        side.serving = state["server"] == key
        if side.serving and state["server_no"]:
            side.serve_note = "1st server" if state["server_no"] == 1 else "2nd server"
        elif side.serving and state["serve_from"]:
            side.serve_note = f"from the {state['serve_from']}"
    screen.label = "Playing" if single else f"{word} {len(state['games'])}"
    screen.games = [
        g | {"title": f"{word} {n}"}
        for n, g in enumerate(state["games"], start=1)
        if g["winner"] or g["a"] or g["b"]
    ]
    names = {"a": screen.sides[0].name, "b": screen.sides[1].name}
    if state["match_point"]:
        screen.note = "Match point: " + " and ".join(names[s] for s in state["match_point"])
    elif state["game_point"]:
        screen.note = f"{word} point: " + " and ".join(names[s] for s in state["game_point"])


def sport_screen(match: Match) -> SportScreen:
    final = match.status in (Match.Status.COMPLETED, Match.Status.ABANDONED)
    stage = "result" if final else "live" if match.summary else "scheduled"
    screen = SportScreen(match, stage, sides=[Side(match.team_a.name), Side(match.team_b.name)])
    for side, team in zip(screen.sides, (match.team_a_id, match.team_b_id), strict=True):
        side.winner = final and match.winner_id == team
    if match.summary:
        fill = _football if match.sport == Sport.FOOTBALL else _rally
        fill(screen, sport_io.match_rules(match), match.summary)
    return screen


def announcement(screen: SportScreen) -> str:
    if screen.stage == "result":
        return screen.match.result_text or "Match over"
    if screen.stage == "scheduled":
        return ""
    a, b = screen.sides
    return f"{a.name} {a.score}, {b.name} {b.score}. {screen.note or screen.label}"


def sport_card(match: Match) -> dict[str, Any]:
    """The match in the live feed. Cricket's card is `api.live._card`."""
    screen = sport_screen(match)
    return {
        "label": screen.label,
        "note": screen.note,
        "sides": [
            {"name": s.name, "score": s.score, "won": s.won, "serving": s.serving}
            for s in screen.sides
        ],
        "games": [[g["a"], g["b"]] for g in screen.games],
        "clock": screen.clock,
    }
