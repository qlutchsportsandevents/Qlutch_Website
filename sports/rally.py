"""Badminton, pickleball and volleyball: rallies make points, points make games, games make
the match.

Events: `serve` (who serves first in this game; needed before the first, allowed before any)
and `rally` (who won it).
"""

from __future__ import annotations

from .base import SIDES, SportError, finish, other


def new_state(rules: dict) -> dict:
    return {
        "phase": "ready",
        "games": [{"a": 0, "b": 0, "winner": None}],
        "won": {"a": 0, "b": 0},
        "server": None,
        #: Side-out pickleball doubles only: 1 or 2.
        "server_no": None,
        #: Which side of the court the serve comes from, where the score decides it.
        "serve_from": None,
        "first_server": None,
        #: No rally played yet in this game, so who serves first can still be changed.
        "fresh": True,
        #: Sides one rally away from the game, and from the match.
        "game_point": [],
        "match_point": [],
        #: How many times the sides have changed ends.
        "ends": 0,
        "winner": None,
        "how": None,
    }


def target(rules: dict, state: dict) -> int:
    """Points to win the game being played."""
    decider = len(state["games"]) == rules["best_of"]
    return rules["last_points"] if decider and rules["last_points"] else rules["points"]


def _wins(rules: dict, goal: int, mine: int, theirs: int) -> bool:
    if rules["cap"] and mine >= max(rules["cap"], goal):
        return True
    return mine >= goal and mine - theirs >= rules["win_by"]


def _new_game_server(rules: dict, state: dict, server: str) -> None:
    state["server"] = server
    state["first_server"] = server
    # The side serving first in a game gets one server, not two ("0-0-2").
    state["server_no"] = 2 if rules["side_out"] and rules["doubles"] else None


def _outlook(rules: dict, sport: str, state: dict) -> None:
    """Fill in what the scoreboard says about the next rally."""
    state["game_point"], state["match_point"], state["serve_from"] = [], [], None
    if state["phase"] != "playing":
        return
    game, goal = state["games"][-1], target(rules, state)
    needed = rules["best_of"] // 2 + 1
    for side in SIDES:
        scores = not rules["side_out"] or side == state["server"]
        if scores and _wins(rules, goal, game[side] + 1, game[other(side)]):
            state["game_point"].append(side)
            if state["won"][side] + 1 == needed:
                state["match_point"].append(side)
    if sport == "badminton" or (sport == "pickleball" and not rules["doubles"]):
        state["serve_from"] = "right" if game[state["server"]] % 2 == 0 else "left"


def _rally(rules: dict, sport: str, state: dict, side: str) -> None:
    game, server = state["games"][-1], state["server"]
    goal = target(rules, state)
    state["fresh"] = False
    if rules["side_out"] and side != server:
        # The serving side lost the rally: no point, and the serve moves on.
        if state["server_no"] == 1:
            state["server_no"] = 2
        else:
            state["server"] = side
            state["server_no"] = 1 if rules["doubles"] else None
        return
    game[side] += 1
    state["server"] = side
    # In the last game the sides also change ends when the leader gets half way.
    if (
        len(state["games"]) == rules["best_of"]
        and game[side] == (goal + 1) // 2
        and game[other(side)] < game[side]
    ):
        state["ends"] += 1
    if not _wins(rules, goal, game[side], game[other(side)]):
        return
    game["winner"] = side
    state["won"][side] += 1
    if state["won"][side] == rules["best_of"] // 2 + 1:
        finish(state, side, "normal")
        return
    state["games"].append({"a": 0, "b": 0, "winner": None})
    state["fresh"] = True
    state["ends"] += 1
    # Badminton: the winner serves next. The others take turns to serve first.
    first = side if sport == "badminton" else other(state["first_server"])
    _new_game_server(rules, state, first)


def apply(rules: dict, sport: str, state: dict, event: dict) -> None:
    if event["kind"] == "serve":
        if not state["fresh"]:
            raise SportError("game_started", "This game has started: undo back to its start.")
        state["phase"] = "playing"
        _new_game_server(rules, state, event["side"])
    else:  # a rally: clean_event lets nothing else through
        if state["phase"] == "ready":
            raise SportError("no_server", "Pick who serves first.")
        _rally(rules, sport, state, event["side"])
    _outlook(rules, sport, state)


def tidy(state: dict) -> dict:
    """A finished match has nothing coming next."""
    if state["phase"] == "done":
        state["game_point"], state["match_point"] = [], []
        state["server"] = state["server_no"] = state["serve_from"] = None
    return state
