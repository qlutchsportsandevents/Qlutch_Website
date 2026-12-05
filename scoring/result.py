"""Match results, derived from the final state. Abandonment and bowl-outs happen off the
ball log, so they are passed in by the caller (from the Match record)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from .events import TeamId
from .rules import TieHandling
from .state import InningsState, MatchState


class ResultKind(StrEnum):
    IN_PROGRESS = "in_progress"
    WIN = "win"
    TIE = "tie"
    NO_RESULT = "no_result"
    AWAITING_BOWL_OUT = "awaiting_bowl_out"


class DecidedBy(StrEnum):
    NORMAL = "normal"
    SUPER_OVER = "super_over"
    BOWL_OUT = "bowl_out"


@dataclass(frozen=True, slots=True)
class MatchResult:
    kind: ResultKind
    winner: TeamId | None = None
    by_runs: int | None = None
    by_wickets: int | None = None
    balls_remaining: int | None = None
    decided_by: DecidedBy = DecidedBy.NORMAL


def _wickets_in_hand(state: MatchState, inn: InningsState) -> int:
    alone = state.rules.last_batter_bats_alone
    capacity = len(inn.batting_lineup) - (0 if alone else 1)
    return capacity - inn.wickets


def match_result(
    state: MatchState, *, abandoned: bool = False, bowl_out_winner: TeamId | None = None
) -> MatchResult:
    regulation = [i for i in state.innings if not i.is_super_over]
    if len(regulation) < 2 or not regulation[1].complete:
        return MatchResult(ResultKind.NO_RESULT if abandoned else ResultKind.IN_PROGRESS)
    first, second = regulation
    if second.runs > first.runs:
        return MatchResult(
            ResultKind.WIN,
            winner=second.batting_team,
            by_wickets=_wickets_in_hand(state, second),
            balls_remaining=second.balls_remaining,
        )
    if second.runs < first.runs:
        return MatchResult(
            ResultKind.WIN, winner=first.batting_team, by_runs=first.runs - second.runs
        )

    unfinished = ResultKind.TIE if abandoned else ResultKind.IN_PROGRESS
    handling = state.rules.tie_handling
    if handling is TieHandling.SHARED:
        return MatchResult(ResultKind.TIE)
    if handling is TieHandling.BOWL_OUT:
        if bowl_out_winner is None:
            return MatchResult(ResultKind.TIE if abandoned else ResultKind.AWAITING_BOWL_OUT)
        if bowl_out_winner not in (first.batting_team, second.batting_team):
            raise ValueError("bowl_out_winner must be one of the two teams")
        return MatchResult(ResultKind.WIN, winner=bowl_out_winner, decided_by=DecidedBy.BOWL_OUT)

    super_overs = [i for i in state.innings if i.is_super_over]
    for a, b in zip(super_overs[::2], super_overs[1::2], strict=False):
        if not b.complete:
            break
        if a.runs != b.runs:
            winner = a.batting_team if a.runs > b.runs else b.batting_team
            return MatchResult(ResultKind.WIN, winner=winner, decided_by=DecidedBy.SUPER_OVER)
    return MatchResult(unfinished)


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def result_text(result: MatchResult, team_name: Callable[[TeamId], str] = str) -> str:
    match result.kind:
        case ResultKind.IN_PROGRESS:
            return "In progress"
        case ResultKind.NO_RESULT:
            return "No result"
        case ResultKind.TIE:
            return "Match tied"
        case ResultKind.AWAITING_BOWL_OUT:
            return "Match tied; a bowl-out will decide it"
    name = team_name(result.winner)
    if result.decided_by is DecidedBy.SUPER_OVER:
        return f"{name} won the super over"
    if result.decided_by is DecidedBy.BOWL_OUT:
        return f"{name} won the bowl-out"
    if result.by_runs is not None:
        return f"{name} won by {_plural(result.by_runs, 'run')}"
    text = f"{name} won by {_plural(result.by_wickets or 0, 'wicket')}"
    if result.balls_remaining:
        text += f" ({_plural(result.balls_remaining, 'ball')} left)"
    return text
