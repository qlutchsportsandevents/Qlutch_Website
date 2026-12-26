"""What the offline scorer needs: a snapshot of the innings in progress, and JSON events.

The browser keeps scoring without a signal by applying taps to this snapshot with a small
JavaScript copy of the engine's crease rules (`static/js/scoring-engine.js`). The
snapshot carries exactly the fields that copy reads, so the two can be compared field
by field (`matches/tests/test_offline_parity.py`). The server engine stays the authority:
every queued ball is replayed here, strictly, when it syncs.
"""

from __future__ import annotations

from typing import Any

from scoring import (
    BallEvent,
    End,
    EventKind,
    Extra,
    MatchState,
    PenaltyTo,
    Rules,
    Wicket,
    WicketType,
    replay,
)
from scoring.engine import new_match
from scoring.state import InningsState

from .scorer import delivery_cell


def innings_snapshot(state: MatchState) -> dict[str, Any] | None:
    """The current innings, as the JS engine's starting state. None once the match is over."""
    if state.finished:
        return None
    return innings_dict(state.current, state.rules)


def innings_dict(inn: InningsState, r: Rules) -> dict[str, Any]:
    """One innings in the JS engine's shape (also used to compare the two engines)."""
    over = inn.overs[-1] if inn.overs else None
    return {
        "rules": {
            "balls_per_over": r.balls_per_over,
            "max_overs_per_bowler": r.max_overs_per_bowler,
            "allow_consecutive_overs": r.allow_consecutive_overs,
            "wide_runs": r.wide_runs,
            "wide_rebowl": r.wide_rebowl,
            "no_ball_runs": r.no_ball_runs,
            "no_ball_rebowl": r.no_ball_rebowl,
            "free_hit": r.free_hit,
            "last_batter_bats_alone": r.last_batter_bats_alone,
            "retire_at_runs": r.retire_at_runs,
            "retired_may_return": r.retired_may_return,
        },
        "number": inn.number,
        "super_over": inn.is_super_over,
        "batting_team": inn.batting_team,
        "bowling_team": inn.bowling_team,
        "batting_lineup": list(inn.batting_lineup),
        "bowling_lineup": list(inn.bowling_lineup),
        "max_legal_balls": inn.max_legal_balls,
        "max_wickets": inn.max_wickets,
        "target": inn.target,
        "runs": inn.runs,
        "wickets": inn.wickets,
        "legal_balls": inn.legal_balls,
        "balls_this_over": inn.balls_this_over,
        "deliveries_this_over": inn.deliveries_this_over,
        "striker": inn.striker,
        "non_striker": inn.non_striker,
        "alone": inn.alone,
        "current_bowler": inn.current_bowler,
        "over_bowlers": list(inn.over_bowlers),
        "barred_bowlers": sorted(inn.barred_bowlers),
        "free_hit": inn.free_hit,
        "complete": inn.complete,
        "end_reason": inn.end_reason.value if inn.end_reason else None,
        # In batting order of arrival: the order "available batters" depends on.
        "batters": [
            {
                "player": b.player,
                "status": b.status.value,
                "runs": b.runs,
                "balls": b.balls,
                "returned": b.returned,
                "retired_by_rule": b.retired_by_rule,
            }
            for b in inn.batters.values()
        ],
        "bowlers": [
            {
                "player": b.player,
                "legal_balls": b.legal_balls,
                "runs": b.runs,
                "wickets": b.wickets,
                "maidens": b.maidens,
            }
            for b in inn.bowlers.values()
        ],
        "over": None
        if over is None
        else {
            "index": over.number,
            "bowlers": list(over.bowlers),
            "bowler_runs": over.bowler_runs,
            "cells": [
                {"mark": c.mark, "tone": c.tone, "legal": d.legal}
                for d in inn.deliveries
                if d.over == over.number
                for c in [delivery_cell(d)]
            ],
        },
    }


def scoring_snapshot(match, state: MatchState, names: dict[int, str]) -> dict[str, Any]:
    """Everything the offline scorer stores for a match: the innings now, the innings as it
    was before the last ball (so one synced ball can be undone offline), and names."""
    balls = list(match.balls.order_by("seq").values_list("id", flat=True))
    snap: dict[str, Any] = {
        "match": match.pk,
        "seq": len(balls),
        "version": match.version,
        "names": {str(k): v for k, v in names.items()},
        "teams": {str(match.team_a_id): match.team_a.name, str(match.team_b_id): match.team_b.name},
        "innings": innings_snapshot(state),
        "last_ball": str(balls[-1]) if balls else None,
        "before_last": None,
    }
    if balls:
        from .engine_io import build_setup, stored_events

        events = stored_events(match)[:-1]
        before = replay(build_setup(match), events) if events else new_match(build_setup(match))
        prev = innings_snapshot(before)
        # Only useful while the undo stays inside the innings being scored.
        if prev and snap["innings"] and prev["number"] == snap["innings"]["number"]:
            snap["before_last"] = prev
    return snap


# --- Events as JSON ------------------------------------------------------------------------


class BadEvent(ValueError):
    pass


def _int_or_none(value) -> int | None:
    if value in (None, ""):
        return None
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise BadEvent("player ids are integers")
    try:
        return int(value)
    except ValueError as exc:
        raise BadEvent("player ids are integers") from exc


def event_from_json(data: dict[str, Any], *, any_kind: bool = False) -> BallEvent:
    """An event from a phone. The web scorer queues only deliveries; the app has the whole
    engine, so it may send any kind."""
    if not isinstance(data, dict):
        raise BadEvent("event must be an object")
    if not any_kind and data.get("kind", "delivery") != "delivery":
        raise BadEvent("only deliveries can be sent here")
    try:
        event_kind = EventKind(data.get("kind", "delivery"))
        penalty_runs = int(data.get("penalty_runs", 0))
        penalty_to = PenaltyTo(data.get("penalty_to", "batting"))
        runs = int(data.get("runs", 0))
        extra_runs = int(data.get("extra_runs", 0))
        extra = Extra(data.get("extra", "none"))
        no_ball_extra = Extra(data.get("no_ball_extra", "bye"))
    except (TypeError, ValueError) as exc:
        raise BadEvent(str(exc)) from exc
    wicket = None
    if w := data.get("wicket"):
        if not isinstance(w, dict):
            raise BadEvent("wicket must be an object")
        try:
            kind = WicketType(w.get("kind"))
            end = End(w["end"]) if w.get("end") else None
        except ValueError as exc:
            raise BadEvent(str(exc)) from exc
        fielders = w.get("fielders") or []
        if not isinstance(fielders, list) or len(fielders) > 2:
            raise BadEvent("at most two fielders")
        wicket = Wicket(
            kind,
            _int_or_none(w.get("player_out")),
            fielders=tuple(_int_or_none(f) for f in fielders),
            end=end,
        )
    return BallEvent(
        kind=event_kind,
        striker=_int_or_none(data.get("striker")),
        non_striker=_int_or_none(data.get("non_striker")),
        bowler=_int_or_none(data.get("bowler")),
        runs=runs,
        boundary=bool(data.get("boundary", False)),
        extra=extra,
        extra_runs=extra_runs,
        no_ball_extra=no_ball_extra,
        wicket=wicket,
        penalty_runs=penalty_runs if any_kind else 0,
        penalty_to=penalty_to,
        bowler_replaced=any_kind and data.get("bowler_replaced") is True,
    )
