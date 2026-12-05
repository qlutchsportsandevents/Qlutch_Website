"""Points table and net run rate.

NRR = runs scored / overs faced  -  runs conceded / overs bowled, over all counted matches.

* Overs are computed from balls (5.3 overs is 33 balls, i.e. 5.5 overs, never "5.3").
* A side bowled out is charged its full over quota, not the overs it actually lasted.
* No-result and abandoned matches give points but are left out of NRR.
* Super overs never count toward NRR; only the two regulation innings do.

Exact arithmetic with Fraction; rounded to 3 places only for display.
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from fractions import Fraction

from .result import MatchResult, ResultKind
from .state import InningsEnd, MatchState

THREE_PLACES = Decimal("0.001")


class Outcome(StrEnum):
    WIN = "win"
    TIE = "tie"
    NO_RESULT = "no_result"


@dataclass(frozen=True, slots=True)
class InningsFigure:
    runs: int
    legal_balls: int
    all_out: bool


@dataclass(frozen=True, slots=True)
class MatchRecord:
    team_a: Hashable
    team_b: Hashable
    outcome: Outcome
    winner: Hashable | None = None
    a_batting: InningsFigure | None = None
    b_batting: InningsFigure | None = None
    balls_per_innings: int = 36

    def __post_init__(self) -> None:
        if self.outcome is Outcome.WIN and self.winner not in (self.team_a, self.team_b):
            raise ValueError("a win needs a winner from the two teams")
        if self.outcome is not Outcome.NO_RESULT and (
            self.a_batting is None or self.b_batting is None
        ):
            raise ValueError("a completed match needs both innings figures")


@dataclass(frozen=True, slots=True)
class PointsSystem:
    win: int = 2
    tie: int = 1
    no_result: int = 1
    loss: int = 0


@dataclass
class StandingRow:
    team: Hashable
    played: int = 0
    won: int = 0
    lost: int = 0
    tied: int = 0
    no_result: int = 0
    points: int = 0
    runs_for: int = 0
    balls_faced: int = 0
    runs_against: int = 0
    balls_bowled: int = 0
    position: int = 0
    _nrr_exact: Fraction = field(default=Fraction(0), repr=False)

    @property
    def nrr(self) -> Decimal:
        return Decimal(self._nrr_exact.numerator) / Decimal(self._nrr_exact.denominator)

    @property
    def nrr_display(self) -> Decimal:
        return self.nrr.quantize(THREE_PLACES, rounding=ROUND_HALF_UP)


def net_run_rate(
    runs_for: int, balls_faced: int, runs_against: int, balls_bowled: int, balls_per_over: int = 6
) -> Fraction:
    rate_for = Fraction(runs_for * balls_per_over, balls_faced) if balls_faced else Fraction(0)
    rate_against = (
        Fraction(runs_against * balls_per_over, balls_bowled) if balls_bowled else Fraction(0)
    )
    return rate_for - rate_against


def _charged_balls(figure: InningsFigure, quota: int) -> int:
    return quota if figure.all_out else figure.legal_balls


def compute_standings(
    teams: Sequence[Hashable],
    matches: Sequence[MatchRecord],
    points: PointsSystem = PointsSystem(),
    *,
    balls_per_over: int = 6,
    manual_order: Sequence[Hashable] = (),
) -> list[StandingRow]:
    """Sorted table: points, then NRR, then head-to-head points, then `manual_order`."""
    rows = {t: StandingRow(team=t) for t in teams}
    for m in matches:
        a, b = rows[m.team_a], rows[m.team_b]
        a.played += 1
        b.played += 1
        if m.outcome is Outcome.NO_RESULT:
            for row in (a, b):
                row.no_result += 1
                row.points += points.no_result
            continue
        if m.outcome is Outcome.TIE:
            for row in (a, b):
                row.tied += 1
                row.points += points.tie
        else:
            winner, loser = (a, b) if m.winner == m.team_a else (b, a)
            winner.won += 1
            winner.points += points.win
            loser.lost += 1
            loser.points += points.loss
        assert m.a_batting is not None
        assert m.b_batting is not None
        quota = m.balls_per_innings
        a.runs_for += m.a_batting.runs
        a.balls_faced += _charged_balls(m.a_batting, quota)
        a.runs_against += m.b_batting.runs
        a.balls_bowled += _charged_balls(m.b_batting, quota)
        b.runs_for += m.b_batting.runs
        b.balls_faced += _charged_balls(m.b_batting, quota)
        b.runs_against += m.a_batting.runs
        b.balls_bowled += _charged_balls(m.a_batting, quota)

    for row in rows.values():
        row._nrr_exact = net_run_rate(
            row.runs_for, row.balls_faced, row.runs_against, row.balls_bowled, balls_per_over
        )

    manual_rank = {t: i for i, t in enumerate(manual_order)}
    team_rank = {t: i for i, t in enumerate(teams)}

    def head_to_head(team: Hashable) -> int:
        row = rows[team]
        rivals = {
            r.team
            for r in rows.values()
            if r.points == row.points and r._nrr_exact == row._nrr_exact
        }
        total = 0
        for m in matches:
            if {m.team_a, m.team_b} <= rivals and team in (m.team_a, m.team_b):
                if m.outcome is Outcome.WIN:
                    total += points.win if m.winner == team else points.loss
                else:
                    total += points.tie if m.outcome is Outcome.TIE else points.no_result
        return total

    ordered = sorted(
        rows.values(),
        key=lambda r: (
            -r.points,
            -r._nrr_exact,
            -head_to_head(r.team),
            manual_rank.get(r.team, len(manual_rank)),
            team_rank[r.team],
        ),
    )
    for i, row in enumerate(ordered, start=1):
        row.position = i
    return ordered


def match_record(state: MatchState, result: MatchResult) -> MatchRecord:
    """Build a points-table record from a finished (or abandoned) match."""
    setup = state.setup
    team_a, team_b = setup.team_a.team, setup.team_b.team
    quota = setup.rules.max_legal_balls
    if result.kind in (ResultKind.NO_RESULT, ResultKind.IN_PROGRESS):
        return MatchRecord(team_a, team_b, Outcome.NO_RESULT, balls_per_innings=quota)
    regulation = [i for i in state.innings if not i.is_super_over]
    figures = {
        inn.batting_team: InningsFigure(
            inn.runs, inn.legal_balls, inn.end_reason is InningsEnd.ALL_OUT
        )
        for inn in regulation
    }
    outcome = Outcome.WIN if result.kind is ResultKind.WIN else Outcome.TIE
    return MatchRecord(
        team_a,
        team_b,
        outcome,
        winner=result.winner if outcome is Outcome.WIN else None,
        a_batting=figures[team_a],
        b_batting=figures[team_b],
        balls_per_innings=quota,
    )
