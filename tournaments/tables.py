"""Points tables for the public pages, read from the cached TeamStanding rows."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from scoring.fixtures import SlotKind
from stats.models import TeamStanding

from .models import Group, Stage, Tournament
from .services import parse_slot


@dataclass
class TableRow:
    position: int
    team: str
    played: int = 0
    won: int = 0
    lost: int = 0
    tied: int = 0
    no_result: int = 0
    points: int = 0
    nrr: Decimal = Decimal("0.000")
    qualifies: bool = False
    #: Every sport but cricket: goals or rally points, and games or sets, won less lost.
    score_diff: int = 0
    sets_diff: int = 0

    @property
    def nrr_text(self) -> str:
        """+1.250, -0.400, 0.000: the sign is part of the number people read."""
        return f"+{self.nrr}" if self.nrr > 0 else str(self.nrr)

    @property
    def score_text(self) -> str:
        return f"{self.score_diff:+d}" if self.score_diff else "0"

    @property
    def sets_text(self) -> str:
        return f"{self.sets_diff:+d}" if self.sets_diff else "0"


@dataclass
class Table:
    name: str  # "" for a plain league
    rows: list[TableRow] = field(default_factory=list)
    qualifiers: int = 0


def qualifier_counts(tournament: Tournament) -> dict[str, int]:
    """How many teams go through from each group ("" = the league), read from the
    knockout placeholders ("A2", "League #4") that fixtures were made with."""
    counts: dict[str, int] = defaultdict(int)
    labels = tournament.matches.values_list("team_a_source", "team_b_source")
    for label in (x for pair in labels for x in pair):
        slot = parse_slot(label)
        if slot is None or slot.position is None:
            continue
        key = slot.group if slot.kind is SlotKind.GROUP_POSITION else ""
        counts[key] = max(counts[key], slot.position)
    return counts


def points_tables(tournament: Tournament) -> list[Table]:
    groups = (
        Group.objects.filter(stage__tournament=tournament)
        .select_related("stage")
        .order_by("stage__order", "stage_id", "name")
    )
    counts = qualifier_counts(tournament)
    tables = []
    for group in groups:
        is_group = group.stage.kind == Stage.Kind.GROUP
        n = counts.get(group.name if is_group else "", 0)
        standings = list(
            TeamStanding.objects.filter(group=group).select_related("team").order_by("position")
        )
        if standings:
            rows = [
                TableRow(
                    s.position,
                    s.team.name,
                    s.played,
                    s.won,
                    s.lost,
                    s.tied,
                    s.no_result,
                    s.points,
                    s.nrr,
                    score_diff=s.score_for - s.score_against,
                    sets_diff=s.sets_for - s.sets_against,
                )
                for s in standings
            ]
        else:  # nothing finished yet: every team on zero, in seed order
            names = group.groupteam_set.order_by("seed", "id").values_list("team__name", flat=True)
            rows = [TableRow(i, name) for i, name in enumerate(names, start=1)]
        for row in rows[:n]:
            row.qualifies = True
        tables.append(Table(f"Group {group.name}" if is_group else "", rows, n))
    return tables
