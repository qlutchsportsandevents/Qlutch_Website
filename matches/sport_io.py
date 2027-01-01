"""Between the `sports` engines and the database, for every sport but cricket.

The counterpart of `engine_io.py`. A match's events are its `MatchEvent` rows that haven't
been undone; everything else (status, winner, words, `summary`) is worked out from them here.
"""

from __future__ import annotations

import sports
from core.models import Sport
from sports import SportError
from sports.words import result_text, score_text

from .models import Match

#: Longest log a match can have. A five-set volleyball match is about 230 rallies.
MAX_EVENTS = 1500


def current_rules(match: Match) -> dict:
    """The rules this match would start under now: the sport's own, then the tournament's,
    then this match's. A knockout match has to have a winner."""
    chosen: dict = {}
    if match.tournament_id:
        chosen |= match.tournament.rules_or_default.sport_rules or {}
    if match.sport == Sport.FOOTBALL and match.stage_id and not match.stage.has_table:
        chosen["needs_winner"] = True
    return sports.clean_rules(match.sport, chosen | (match.rules_override or {}))


def match_rules(match: Match) -> dict:
    """Frozen once the first event is in."""
    return match.rules_snapshot or current_rules(match)


def live_events(match: Match):
    return match.events.filter(undone_at=None).order_by("seq")


def replay(match: Match, events: list[dict] | None = None) -> dict:
    if events is None:
        events = list(live_events(match).values_list("data", flat=True))
    return sports.replay(match.sport, match_rules(match), events)


def derive(match: Match) -> None:
    """Set the match's status, result and summary from its log. The caller saves it."""
    state = replay(match) if match.rules_snapshot else None
    match.summary = state
    if match.result_type == Match.ResultType.AWARDED:
        return  # an admin's decision, which the log can't change
    match.result_type, match.winner_id = "", None
    match.decided_by, match.result_text = "", ""
    if state is not None and state["phase"] == "done":
        names = {"a": match.team_a.name, "b": match.team_b.name}
        match.result_text = result_text(match.sport, state, names)[:120]
        if state["how"] == "abandoned":
            match.status = Match.Status.ABANDONED
            match.result_type = Match.ResultType.NO_RESULT
            return
        match.status = Match.Status.COMPLETED
        if state["winner"] is None:
            match.result_type = Match.ResultType.TIE
            return
        match.result_type = Match.ResultType.WIN
        match.decided_by = state["how"]
        match.winner_id = match.team_a_id if state["winner"] == "a" else match.team_b_id
    elif match.status == Match.Status.ABANDONED:  # called off by an admin
        match.result_type = Match.ResultType.NO_RESULT
        match.result_text = "No result"
    else:
        match.status = Match.Status.LIVE if state else Match.Status.SCHEDULED


def sets_and_points(match: Match) -> tuple[tuple[int, int], tuple[int, int]]:
    """(games won, points or goals) for the league table, team A first."""
    state = match.summary
    if not state:
        return (0, 0), (0, 0)
    if match.sport == Sport.FOOTBALL:
        return (0, 0), (state["score"]["a"], state["score"]["b"])
    points = tuple(sum(g[side] for g in state["games"]) for side in ("a", "b"))
    return (state["won"]["a"], state["won"]["b"]), points


__all__ = [
    "MAX_EVENTS",
    "SportError",
    "current_rules",
    "derive",
    "live_events",
    "match_rules",
    "replay",
    "result_text",
    "score_text",
    "sets_and_points",
]
