"""The engine's input: match setup and ball events.

Each delivery names its striker, non-striker and bowler explicitly. The engine checks
them against what it expects instead of inferring them, which keeps undo, edits and
replays trivial: the event log is a faithful record of who was where.
"""

from __future__ import annotations

from collections.abc import Hashable
from dataclasses import dataclass
from enum import StrEnum

from .rules import Extra, Rules, WicketType

type PlayerId = Hashable
type TeamId = Hashable


class EventKind(StrEnum):
    DELIVERY = "delivery"
    RETIREMENT = "retirement"  # between deliveries
    TIMED_OUT = "timed_out"  # the incoming batter, before they face
    PENALTY = "penalty"  # 5 penalty runs etc., between deliveries


class End(StrEnum):
    STRIKER = "striker"
    NON_STRIKER = "non_striker"


class PenaltyTo(StrEnum):
    BATTING = "batting"
    FIELDING = "fielding"


@dataclass(frozen=True, slots=True)
class Wicket:
    kind: WicketType
    player_out: PlayerId
    #: Catcher, keeper, or the fielders involved in a run out (first = main fielder).
    fielders: tuple[PlayerId, ...] = ()
    #: For run outs: the end where the wicket was broken (decides the vacancy).
    end: End | None = None


@dataclass(frozen=True, slots=True)
class BallEvent:
    kind: EventKind = EventKind.DELIVERY
    striker: PlayerId | None = None
    non_striker: PlayerId | None = None  # None only when the last batter bats alone
    bowler: PlayerId | None = None
    #: Runs credited to the striker off the bat, overthrows included.
    runs: int = 0
    #: The running part of this ball (bat runs, or the extras) went to the boundary.
    boundary: bool = False
    extra: Extra = Extra.NONE
    #: Runs run (or a boundary) on a wide; byes or leg-byes; byes/leg-byes off a no-ball.
    extra_runs: int = 0
    #: On a no-ball, what `extra_runs` are: Extra.BYE or Extra.LEG_BYE.
    no_ball_extra: Extra = Extra.BYE
    wicket: Wicket | None = None
    penalty_runs: int = 0
    penalty_to: PenaltyTo = PenaltyTo.BATTING
    #: The bowler took over mid-over because the previous bowler could not continue.
    bowler_replaced: bool = False
    #: Client-minted id; used by the service layer for idempotency, ignored here.
    id: str | None = None


@dataclass(frozen=True, slots=True)
class TeamSheet:
    team: TeamId
    players: tuple[PlayerId, ...]  # the playing XI


@dataclass(frozen=True, slots=True)
class MatchSetup:
    rules: Rules
    team_a: TeamSheet
    team_b: TeamSheet
    batting_first: TeamId

    def __post_init__(self) -> None:
        if self.team_a.team == self.team_b.team:
            raise ValueError("the two teams must be different")
        if self.batting_first not in (self.team_a.team, self.team_b.team):
            raise ValueError("batting_first must be one of the two teams")
        for sheet in (self.team_a, self.team_b):
            if len(sheet.players) < 2:
                raise ValueError(f"team {sheet.team!r} needs at least 2 players")
            if len(set(sheet.players)) != len(sheet.players):
                raise ValueError(f"team {sheet.team!r} lists a player twice")
        if set(self.team_a.players) & set(self.team_b.players):
            raise ValueError("a player cannot play for both teams")

    def sheet(self, team: TeamId) -> TeamSheet:
        return self.team_a if team == self.team_a.team else self.team_b

    def other(self, team: TeamId) -> TeamId:
        return self.team_b.team if team == self.team_a.team else self.team_a.team
