"""League tables for every sport but cricket."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass


@dataclass
class Row:
    team: int
    played: int = 0
    won: int = 0
    lost: int = 0
    drawn: int = 0
    no_result: int = 0
    points: int = 0
    #: Goals, or rally points.
    score_for: int = 0
    score_against: int = 0
    #: Games or sets. Always 0 in football.
    sets_for: int = 0
    sets_against: int = 0


@dataclass(frozen=True)
class Result:
    """One finished match. `winner` is None for a draw; `counted` is False for no result."""

    a: int
    b: int
    winner: int | None
    counted: bool = True
    score: tuple[int, int] = (0, 0)
    sets: tuple[int, int] = (0, 0)


def table(
    teams: Iterable[int],
    results: list[Result],
    *,
    win: int,
    draw: int,
    no_result: int,
    loss: int,
    manual_order: Sequence[int] = (),
) -> list[Row]:
    """Rows in order: points, then the matches between the teams level on points, then the
    difference in games, then in points or goals, then the most scored, then wins, then
    `manual_order` (a draw of lots)."""
    rows = {team: Row(team) for team in teams}
    for r in results:
        for me, _them, i in ((r.a, r.b, 0), (r.b, r.a, 1)):
            row = rows[me]
            row.played += 1
            if not r.counted:
                row.no_result += 1
                row.points += no_result
                continue
            if r.winner is None:
                row.drawn += 1
                row.points += draw
            elif r.winner == me:
                row.won += 1
                row.points += win
            else:
                row.lost += 1
                row.points += loss
            row.score_for += r.score[i]
            row.score_against += r.score[1 - i]
            row.sets_for += r.sets[i]
            row.sets_against += r.sets[1 - i]

    def between(row: Row) -> int:
        """Points `row` took off the teams level with it, once they have all met."""
        level = {t for t, other in rows.items() if other.points == row.points}
        met = [r for r in results if r.counted and r.a in level and r.b in level]
        pairs = {frozenset((r.a, r.b)) for r in met}
        if len(pairs) < len(level) * (len(level) - 1) // 2:
            return 0
        mine = [r for r in met if row.team in (r.a, r.b)]
        won = sum(r.winner == row.team for r in mine)
        return won * win + sum(r.winner is None for r in mine) * draw

    lots = {team: i for i, team in enumerate(manual_order)}
    keys = {
        team: (
            -row.points,
            -between(row),
            row.sets_against - row.sets_for,
            row.score_against - row.score_for,
            -row.score_for,
            -row.won,
            lots.get(team, len(lots)),
        )
        for team, row in rows.items()
    }
    return sorted(rows.values(), key=lambda row: keys[row.team])
