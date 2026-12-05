"""The engine's output: match state derived by folding ball events.

These are plain mutable dataclasses. The engine copies before changing anything, so a
state handed to a caller is never modified behind their back.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from .errors import Issue
from .events import BallEvent, MatchSetup, PlayerId, TeamId, Wicket


class BatterStatus(StrEnum):
    BATTING = "batting"  # at the crease, or not out when the innings ended
    OUT = "out"
    RETIRED = "retired"  # retired hurt / not out: may be able to return


class InningsStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    COMPLETE = "complete"


class InningsEnd(StrEnum):
    ALL_OUT = "all_out"
    OVERS_COMPLETE = "overs_complete"
    TARGET_REACHED = "target_reached"


@dataclass
class BatterLine:
    player: PlayerId
    position: int
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    dots: int = 0
    status: BatterStatus = BatterStatus.BATTING
    wicket: Wicket | None = None
    bowler: PlayerId | None = None  # credited bowler, for the dismissal text
    retired_by_rule: bool = False
    returned: bool = False


@dataclass
class BowlerLine:
    player: PlayerId
    legal_balls: int = 0
    runs: int = 0
    wickets: int = 0
    dots: int = 0
    wides: int = 0
    no_balls: int = 0
    maidens: int = 0
    fours: int = 0
    sixes: int = 0


@dataclass
class FieldingLine:
    player: PlayerId
    catches: int = 0
    stumpings: int = 0
    run_outs_direct: int = 0
    run_outs_assist: int = 0


@dataclass
class Extras:
    wides: int = 0
    no_balls: int = 0
    byes: int = 0
    leg_byes: int = 0
    penalties: int = 0

    @property
    def total(self) -> int:
        return self.wides + self.no_balls + self.byes + self.leg_byes + self.penalties


@dataclass
class FallOfWicket:
    number: int
    runs: int
    player: PlayerId
    legal_balls: int


@dataclass
class Partnership:
    batters: tuple[PlayerId, ...]
    runs: int = 0
    balls: int = 0
    contributions: dict[PlayerId, int] = field(default_factory=dict)
    active: bool = True
    #: Wicket number that ended it, or None (unbroken, or ended by a retirement).
    ended_by_wicket: int | None = None


@dataclass
class DeliveryRecord:
    seq: int  # index of the event in the match log
    over: int  # 0-based over number
    ball: int  # legal balls bowled in this over after this delivery
    legal: bool
    free_hit: bool
    total_runs: int
    mark: str  # short display mark, e.g. "4", "W", "1wd", "nb6"
    score: int  # team score after this delivery
    wickets: int
    event: BallEvent


@dataclass
class OverSummary:
    number: int  # 0-based
    bowlers: list[PlayerId] = field(default_factory=list)
    runs: int = 0
    wickets: int = 0
    marks: list[str] = field(default_factory=list)
    score: int = 0
    wickets_total: int = 0
    #: Runs charged to the bowler in this over (for maidens).
    bowler_runs: int = 0
    legal_balls: int = 0


@dataclass
class InningsState:
    number: int  # 1, 2 regulation; 3+ super overs
    batting_team: TeamId
    bowling_team: TeamId
    batting_lineup: tuple[PlayerId, ...]
    bowling_lineup: tuple[PlayerId, ...]
    is_super_over: bool
    max_legal_balls: int
    max_wickets: int | None  # set for super overs
    target: int | None = None

    runs: int = 0
    wickets: int = 0
    legal_balls: int = 0
    extras: Extras = field(default_factory=Extras)
    batters: dict[PlayerId, BatterLine] = field(default_factory=dict)
    bowlers: dict[PlayerId, BowlerLine] = field(default_factory=dict)
    fielding: dict[PlayerId, FieldingLine] = field(default_factory=dict)

    #: Who is at each end. None at an end means a vacancy, except when `alone`.
    striker: PlayerId | None = None
    non_striker: PlayerId | None = None
    alone: bool = False

    current_bowler: PlayerId | None = None
    over_bowlers: list[PlayerId] = field(default_factory=list)
    barred_bowlers: frozenset[PlayerId] = frozenset()
    balls_this_over: int = 0  # legal
    deliveries_this_over: int = 0  # any, including wides/no-balls
    free_hit: bool = False  # the next delivery is a free hit

    status: InningsStatus = InningsStatus.IN_PROGRESS
    end_reason: InningsEnd | None = None

    fall_of_wickets: list[FallOfWicket] = field(default_factory=list)
    partnerships: list[Partnership] = field(default_factory=list)
    deliveries: list[DeliveryRecord] = field(default_factory=list)
    overs: list[OverSummary] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return self.status is InningsStatus.COMPLETE

    @property
    def vacancies(self) -> list[str]:
        """Ends that need a batter before the next delivery ("striker"/"non_striker")."""
        ends = []
        if self.striker is None:
            ends.append("striker")
        if self.non_striker is None and not self.alone:
            ends.append("non_striker")
        return ends

    @property
    def balls_remaining(self) -> int:
        return self.max_legal_balls - self.legal_balls

    @property
    def runs_needed(self) -> int | None:
        return None if self.target is None else max(self.target - self.runs, 0)


@dataclass
class Violation:
    seq: int
    issues: list[Issue]
    skipped: bool


@dataclass
class MatchState:
    setup: MatchSetup
    innings: list[InningsState] = field(default_factory=list)
    violations: list[Violation] = field(default_factory=list)
    events_seen: int = 0
    #: Penalty runs awarded to a side that has not batted yet in the current pair.
    pending_penalties: dict[TeamId, int] = field(default_factory=dict)
    #: True once nothing more can be scored (a result, or a tie waiting for a bowl-out).
    finished: bool = False

    @property
    def current(self) -> InningsState:
        return self.innings[-1]

    @property
    def rules(self):
        return self.setup.rules
