"""MVP points. Weights are stored per tournament so Qlutch can tune them.

Defaults are sized for 6-over box cricket:
* Batting: 1/run, +1 per four, +2 per six, +0.5 x (runs - 1.25 x balls)
  (rewards scoring faster than 7.5 an over; can go negative), +10 at 30 runs.
* Bowling: 20/wicket, 1/dot, 10/maiden, +0.5 x (1.5 x balls - runs conceded)
  (rewards conceding under 9 an over), +10 at 3 wickets.
* Fielding: 8/catch, 10/stumping, 10 direct run out, 5 per assist.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from .scorecard import PlayerMatchLine

ONE_PLACE = Decimal("0.1")


@dataclass(frozen=True, slots=True)
class MvpWeights:
    run: Decimal = Decimal("1")
    four: Decimal = Decimal("1")
    six: Decimal = Decimal("2")
    strike_factor: Decimal = Decimal("0.5")
    strike_par: Decimal = Decimal("1.25")  # runs per ball (7.5 an over)
    batting_milestone_runs: int = 30
    batting_milestone_bonus: Decimal = Decimal("10")
    wicket: Decimal = Decimal("20")
    dot: Decimal = Decimal("1")
    maiden: Decimal = Decimal("10")
    economy_factor: Decimal = Decimal("0.5")
    economy_par: Decimal = Decimal("1.5")  # runs per ball (9 an over)
    bowling_milestone_wickets: int = 3
    bowling_milestone_bonus: Decimal = Decimal("10")
    catch: Decimal = Decimal("8")
    stumping: Decimal = Decimal("10")
    run_out_direct: Decimal = Decimal("10")
    run_out_assist: Decimal = Decimal("5")

    def to_dict(self) -> dict[str, Any]:
        return {k: str(v) if isinstance(v, Decimal) else v for k, v in asdict(self).items()}

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> MvpWeights:
        """Missing or unknown keys fall back to defaults, so old tournaments keep working."""
        if not data:
            return cls()
        kwargs: dict[str, Any] = {}
        for f in fields(cls):
            if f.name in data:
                raw = data[f.name]
                kwargs[f.name] = int(raw) if f.type == "int" else Decimal(str(raw))
        return cls(**kwargs)


@dataclass(frozen=True, slots=True)
class MvpBreakdown:
    batting: Decimal
    bowling: Decimal
    fielding: Decimal

    @property
    def total(self) -> Decimal:
        return (self.batting + self.bowling + self.fielding).quantize(
            ONE_PLACE, rounding=ROUND_HALF_UP
        )


def mvp_points(line: PlayerMatchLine, w: MvpWeights = MvpWeights()) -> MvpBreakdown:
    batting = Decimal(0)
    if line.batted:
        batting = line.runs * w.run + line.fours * w.four + line.sixes * w.six
        if line.balls:
            batting += w.strike_factor * (line.runs - w.strike_par * line.balls)
        if line.runs >= w.batting_milestone_runs:
            batting += w.batting_milestone_bonus

    bowling = Decimal(0)
    if line.legal_balls_bowled or line.runs_conceded:
        bowling = line.wickets * w.wicket + line.dots_bowled * w.dot + line.maidens * w.maiden
        bowling += w.economy_factor * (w.economy_par * line.legal_balls_bowled - line.runs_conceded)
        if line.wickets >= w.bowling_milestone_wickets:
            bowling += w.bowling_milestone_bonus

    fielding = (
        line.catches * w.catch
        + line.stumpings * w.stumping
        + line.run_outs_direct * w.run_out_direct
        + line.run_outs_assist * w.run_out_assist
    )
    q = ONE_PLACE
    return MvpBreakdown(
        batting.quantize(q, ROUND_HALF_UP),
        bowling.quantize(q, ROUND_HALF_UP),
        Decimal(fielding).quantize(q, ROUND_HALF_UP),
    )
