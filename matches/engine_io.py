"""Translate between database rows and the pure `scoring` engine.

Players and teams are identified to the engine by their primary keys (ints).
"""

from __future__ import annotations

from typing import Any

from scoring import (
    BallEvent,
    End,
    EventKind,
    Extra,
    MatchResult,
    MatchSetup,
    MatchState,
    PenaltyTo,
    Rules,
    TeamSheet,
    Wicket,
    WicketType,
    match_result,
    replay,
)

from .models import Ball, Match

#: Ball fields an event sets. Everything else on Ball is bookkeeping.
EVENT_FIELDS = (
    "kind",
    "striker_id",
    "non_striker_id",
    "bowler_id",
    "runs",
    "is_boundary",
    "extra",
    "extra_runs",
    "no_ball_extra",
    "wicket_type",
    "player_out_id",
    "fielder_id",
    "second_fielder_id",
    "crease_end",
    "penalty_runs",
    "penalty_to",
    "bowler_replaced",
)


def ball_to_event(ball: Ball) -> BallEvent:
    wicket = None
    if ball.wicket_type:
        fielders = tuple(f for f in (ball.fielder_id, ball.second_fielder_id) if f is not None)
        wicket = Wicket(
            kind=WicketType(ball.wicket_type),
            player_out=ball.player_out_id,
            fielders=fielders,
            end=End(ball.crease_end) if ball.crease_end else None,
        )
    return BallEvent(
        kind=EventKind(ball.kind),
        striker=ball.striker_id,
        non_striker=ball.non_striker_id,
        bowler=ball.bowler_id,
        runs=ball.runs,
        boundary=ball.is_boundary,
        extra=Extra(ball.extra),
        extra_runs=ball.extra_runs,
        no_ball_extra=Extra(ball.no_ball_extra),
        wicket=wicket,
        penalty_runs=ball.penalty_runs,
        penalty_to=PenaltyTo(ball.penalty_to),
        bowler_replaced=ball.bowler_replaced,
        id=str(ball.id),
    )


def event_fields(ev: BallEvent) -> dict[str, Any]:
    """Ball field values for an event. Raises ValueError for a shape the table can't hold."""
    w = ev.wicket
    fielders = tuple(w.fielders) if w else ()
    if len(fielders) > 2:
        raise ValueError("a ball can record at most two fielders (a run out and one assist)")
    return {
        "kind": ev.kind.value,
        "striker_id": ev.striker,
        "non_striker_id": ev.non_striker,
        "bowler_id": ev.bowler,
        "runs": ev.runs,
        "is_boundary": ev.boundary,
        "extra": ev.extra.value,
        "extra_runs": ev.extra_runs,
        "no_ball_extra": ev.no_ball_extra.value,
        "wicket_type": w.kind.value if w else "",
        "player_out_id": w.player_out if w else None,
        "fielder_id": fielders[0] if fielders else None,
        "second_fielder_id": fielders[1] if len(fielders) > 1 else None,
        "crease_end": w.end.value if w and w.end else "",
        "penalty_runs": ev.penalty_runs,
        "penalty_to": ev.penalty_to.value,
        "bowler_replaced": ev.bowler_replaced,
    }


def ball_snapshot(ball: Ball) -> dict[str, Any]:
    """JSON-safe copy of a ball's event fields, for the edit log."""
    return {"id": str(ball.id), "seq": ball.seq} | {f: getattr(ball, f) for f in EVENT_FIELDS}


# --- Match-level helpers ----------------------------------------------------------------


def current_rules(match: Match) -> Rules:
    """The rules this match would be played under if the toss happened now."""
    base = match.tournament.rules_or_default.to_rules() if match.tournament else Rules()
    return base.with_overrides(match.rules_override or {})


def match_rules(match: Match) -> Rules:
    """Frozen rules once the toss has happened, otherwise the current ones."""
    if match.rules_snapshot:
        return Rules.from_dict(match.rules_snapshot)
    return current_rules(match)


def build_setup(match: Match) -> MatchSetup:
    """The engine setup: frozen rules, both playing XIs in batting order, and who bats first."""
    sheets = {match.team_a_id: [], match.team_b_id: []}
    for row in match.squad.filter(is_playing=True).order_by("batting_order", "id"):
        sheets[row.team_id].append(row.player_id)
    return MatchSetup(
        rules=match_rules(match),
        team_a=TeamSheet(match.team_a_id, tuple(sheets[match.team_a_id])),
        team_b=TeamSheet(match.team_b_id, tuple(sheets[match.team_b_id])),
        batting_first=match.batting_first.pk,
    )


def stored_events(match: Match) -> list[BallEvent]:
    return [ball_to_event(b) for b in match.balls.order_by("seq")]


def match_state(match: Match, events: list[BallEvent] | None = None) -> MatchState:
    """Lenient replay of the stored log (or of `events`, for edit previews)."""
    return replay(build_setup(match), stored_events(match) if events is None else events)


def result_for(match: Match, state: MatchState) -> MatchResult:
    return match_result(
        state,
        abandoned=match.status == Match.Status.ABANDONED,
        bowl_out_winner=match.bowl_out_winner_id,
    )
