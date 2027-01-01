"""Football, of any size: periods with a running clock, goals, cards, and a shoot-out.

Events: `start` and `end` (of a period), `goal`, `card` and `kick` (in a shoot-out). Each has
`at`, the phone's clock in milliseconds; minutes are measured from the period's own start, so
only the gaps between events matter and nothing has to keep ticking.
"""

from __future__ import annotations

from .base import SportError, finish, other


def new_state(rules: dict) -> dict:
    return {
        "phase": "ready",
        #: The period being played, or last played: 0 before kick-off.
        "period": 0,
        #: When the period being played started; None while the clock is stopped.
        "started_at": None,
        "score": {"a": 0, "b": 0},
        "goals": [],
        "cards": [],
        "kicks": {"a": [], "b": []},
        "first_kick": None,
        #: Who takes the next kick of a shoot-out; None if either may.
        "next_kick": None,
        "winner": None,
        "how": None,
    }


def period_length(rules: dict, period: int) -> int:
    return rules["minutes"] if period <= rules["periods"] else rules["extra_minutes"]


def _before(rules: dict, period: int) -> int:
    """Minutes on the clock when `period` starts."""
    normal = min(period - 1, rules["periods"]) * rules["minutes"]
    return normal + max(period - 1 - rules["periods"], 0) * rules["extra_minutes"]


def minute(rules: dict, state: dict, at: int) -> str:
    """'23', or '45+2' once a period runs over."""
    played = max(at - state["started_at"], 0) // 60_000 + 1
    before, length = _before(rules, state["period"]), period_length(rules, state["period"])
    if played > length:
        return f"{before + length}+{played - length}"
    return str(before + played)


def _end_period(rules: dict, state: dict) -> None:
    state["started_at"] = None
    state["phase"] = "break"
    period, normal = state["period"], rules["periods"]
    last = normal + 2 if period > normal else normal
    if period < last:
        return
    score = state["score"]
    if score["a"] != score["b"]:
        leader = "a" if score["a"] > score["b"] else "b"
        finish(state, leader, "extra_time" if period > normal else "normal")
    elif not rules["needs_winner"]:
        finish(state, None, "normal")
    elif period > normal or not rules["extra_minutes"]:
        state["phase"] = "shootout"


def _kick(rules: dict, state: dict, side: str, scored: bool) -> None:
    kicks = state["kicks"]
    if state["first_kick"] is None:
        state["first_kick"] = side
    elif side != state["next_kick"]:
        raise SportError("not_their_kick", "It's the other side's kick.")
    kicks[side].append(scored)
    first = state["first_kick"]
    level = len(kicks["a"]) == len(kicks["b"])
    state["next_kick"] = first if level else other(first)
    # Decided once one side can't catch up with the kicks it has left. After the first five
    # each, that means a pair of kicks with one scored and one missed.
    goals = {s: sum(kicks[s]) for s in kicks}
    length = max(rules["kicks"], len(kicks["a"]), len(kicks["b"]))
    for s in kicks:
        if goals[s] > goals[other(s)] + length - len(kicks[other(s)]):
            finish(state, s, "penalties")


def apply(rules: dict, sport: str, state: dict, event: dict) -> None:
    kind, phase = event["kind"], state["phase"]
    if kind == "start":
        if phase not in ("ready", "break"):
            raise SportError("already_running", "The clock is already running.")
        state["period"] += 1
        state["phase"], state["started_at"] = "playing", event["at"]
    elif kind == "end":
        if phase != "playing":
            raise SportError("not_running", "The clock isn't running.")
        _end_period(rules, state)
    elif kind in ("goal", "card"):
        if phase != "playing":
            raise SportError("not_running", "Start the clock first.")
        entry = {k: v for k, v in event.items() if k not in ("kind", "at")}
        entry["minute"] = minute(rules, state, event["at"])
        entry["period"] = state["period"]
        if kind == "goal":
            state["score"][event["side"]] += 1
            state["goals"].append(entry)
        else:
            state["cards"].append(entry)
    else:  # a kick: clean_event lets nothing else through
        if phase != "shootout":
            raise SportError("no_shootout", "There's no shoot-out.")
        _kick(rules, state, event["side"], event["scored"])


def tidy(state: dict) -> dict:
    if state["phase"] == "done":
        state["started_at"] = state["next_kick"] = None
    return state
