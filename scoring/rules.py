"""Cricket rules: the configurable match rules plus the fixed laws, as data.

Everything the engine needs to know about *which* outcomes are legal lives here, as
named sets, so a rule is never restated in two places. To add a house rule: add a
field to `Rules`, read it in `engine.py`, and add tests. Nothing else changes.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from enum import StrEnum
from typing import Any


class Extra(StrEnum):
    NONE = "none"
    WIDE = "wide"
    NO_BALL = "no_ball"
    BYE = "bye"
    LEG_BYE = "leg_bye"


class WicketType(StrEnum):
    BOWLED = "bowled"
    CAUGHT = "caught"
    LBW = "lbw"
    RUN_OUT = "run_out"
    STUMPED = "stumped"
    HIT_WICKET = "hit_wicket"
    OBSTRUCTING_FIELD = "obstructing_field"  # includes the old "handled the ball"
    HIT_BALL_TWICE = "hit_ball_twice"
    TIMED_OUT = "timed_out"
    RETIRED_HURT = "retired_hurt"  # not a wicket; may return
    RETIRED_NOT_OUT = "retired_not_out"  # not a wicket (voluntary, or the retire-at-N rule)
    RETIRED_OUT = "retired_out"  # a wicket; never returns


class TieHandling(StrEnum):
    SUPER_OVER = "super_over"
    SHARED = "shared"
    BOWL_OUT = "bowl_out"


class BallType(StrEnum):
    TENNIS = "tennis"
    LEATHER = "leather"
    TAPE = "tape"


# --- Laws as sets ---------------------------------------------------------------------

#: Dismissals credited to the bowler (Law 25 / scoring convention).
BOWLER_CREDITED: frozenset[WicketType] = frozenset(
    {
        WicketType.BOWLED,
        WicketType.CAUGHT,
        WicketType.LBW,
        WicketType.STUMPED,
        WicketType.HIT_WICKET,
    }
)

#: Retirements: recorded between deliveries, not as the outcome of one.
RETIREMENTS: frozenset[WicketType] = frozenset(
    {WicketType.RETIRED_HURT, WicketType.RETIRED_NOT_OUT, WicketType.RETIRED_OUT}
)

#: The batter leaves but the team does not lose a wicket.
NOT_A_TEAM_WICKET: frozenset[WicketType] = frozenset(
    {WicketType.RETIRED_HURT, WicketType.RETIRED_NOT_OUT}
)

#: Dismissals that can only happen to the striker.
STRIKER_ONLY: frozenset[WicketType] = frozenset(
    {
        WicketType.BOWLED,
        WicketType.CAUGHT,
        WicketType.LBW,
        WicketType.STUMPED,
        WicketType.HIT_WICKET,
        WicketType.HIT_BALL_TWICE,
    }
)

#: Dismissals that are the outcome of a delivery.
ON_DELIVERY: frozenset[WicketType] = frozenset(WicketType) - RETIREMENTS - {WicketType.TIMED_OUT}

#: Law 22.6: the only dismissals possible off a wide.
VALID_OFF_WIDE: frozenset[WicketType] = frozenset(
    {
        WicketType.STUMPED,
        WicketType.RUN_OUT,
        WicketType.HIT_WICKET,
        WicketType.OBSTRUCTING_FIELD,
    }
)

#: Law 21.18: the only dismissals possible off a no-ball.
VALID_OFF_NO_BALL: frozenset[WicketType] = frozenset(
    {WicketType.RUN_OUT, WicketType.OBSTRUCTING_FIELD, WicketType.HIT_BALL_TWICE}
)

#: A free hit carries exactly a no-ball's dismissals (same set, so they cannot drift).
VALID_ON_FREE_HIT: frozenset[WicketType] = VALID_OFF_NO_BALL

#: Dismissals on which runs completed before the wicket still count.
RUNS_MAY_COUNT: frozenset[WicketType] = frozenset(
    {WicketType.RUN_OUT, WicketType.OBSTRUCTING_FIELD}
)

#: Dismissals that must name the fielder (the catcher, the keeper).
FIELDER_REQUIRED: frozenset[WicketType] = frozenset({WicketType.CAUGHT, WicketType.STUMPED})

MAX_RUNS_PER_COMPONENT = 7  # e.g. 3 run + 4 overthrows


@dataclass(frozen=True, slots=True)
class Rules:
    """The rules a single match is played under. Frozen into the match at the toss."""

    overs_per_innings: int = 6
    players_per_side: int = 7
    balls_per_over: int = 6
    max_overs_per_bowler: int | None = None
    allow_consecutive_overs: bool = False
    wide_runs: int = 1
    wide_rebowl: bool = True
    no_ball_runs: int = 1
    no_ball_rebowl: bool = True
    free_hit: bool = True
    last_batter_bats_alone: bool = False
    retire_at_runs: int | None = None
    retired_may_return: bool = True
    tie_handling: TieHandling = TieHandling.SUPER_OVER
    super_over_overs: int = 1
    super_over_wickets: int = 2
    ball_type: BallType = BallType.TENNIS

    def __post_init__(self) -> None:
        problems = []
        if self.overs_per_innings < 1:
            problems.append("overs_per_innings must be at least 1")
        if self.players_per_side < 2:
            problems.append("players_per_side must be at least 2")
        if self.balls_per_over < 1:
            problems.append("balls_per_over must be at least 1")
        if self.max_overs_per_bowler is not None and self.max_overs_per_bowler < 1:
            problems.append("max_overs_per_bowler must be at least 1 when set")
        if self.wide_runs < 0 or self.no_ball_runs < 0:
            problems.append("wide_runs and no_ball_runs cannot be negative")
        if self.retire_at_runs is not None and self.retire_at_runs < 1:
            problems.append("retire_at_runs must be at least 1 when set")
        if self.super_over_overs < 1 or self.super_over_wickets < 1:
            problems.append("super over needs at least 1 over and 1 wicket")
        if problems:
            raise ValueError("; ".join(problems))

    @property
    def max_legal_balls(self) -> int:
        return self.overs_per_innings * self.balls_per_over

    def to_dict(self) -> dict[str, Any]:
        """JSON-safe snapshot, stored on the match at the toss."""
        return {k: (str(v) if isinstance(v, StrEnum) else v) for k, v in asdict(self).items()}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Rules:
        """Build from a snapshot. Unknown keys are ignored so old snapshots keep loading."""
        known = {f.name for f in fields(cls)}
        kwargs = {k: v for k, v in data.items() if k in known}
        if "tie_handling" in kwargs:
            kwargs["tie_handling"] = TieHandling(kwargs["tie_handling"])
        if "ball_type" in kwargs:
            kwargs["ball_type"] = BallType(kwargs["ball_type"])
        return cls(**kwargs)

    def with_overrides(self, overrides: dict[str, Any]) -> Rules:
        """Per-match overrides layered on tournament rules."""
        return Rules.from_dict({**self.to_dict(), **overrides})
