"""Fixture generation: round robin, groups, knockout brackets. Pure; saved by a service."""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise

type Pairing = tuple[Hashable, Hashable]


def round_robin(teams: Sequence[Hashable], *, double: bool = False) -> list[list[Pairing]]:
    """Rounds by the circle method. With an odd number of teams one team rests each round."""
    if len(set(teams)) != len(teams):
        raise ValueError("teams must be unique")
    if len(teams) < 2:
        return []
    slots: list[Hashable | None] = list(teams)
    if len(slots) % 2:
        slots.append(None)
    n = len(slots)
    rounds: list[list[Pairing]] = []
    for r in range(n - 1):
        pairs = []
        for i in range(n // 2):
            home, away = slots[i], slots[n - 1 - i]
            if home is None or away is None:
                continue
            if i == 0 and r % 2:  # alternate the fixed team's listing
                home, away = away, home
            pairs.append((home, away))
        rounds.append(pairs)
        slots = [slots[0], slots[-1], *slots[1:-1]]
    if double:
        rounds += [[(b, a) for a, b in rnd] for rnd in rounds]
    return rounds


def back_to_backs(order: Sequence[Pairing]) -> int:
    """How many times a team plays two matches in a row."""
    return sum(len(set(a) & set(b)) for a, b in pairwise(order))


def _rest(order: Sequence[Pairing], team: Hashable) -> int:
    """Matches since `team` last played (larger is more rested)."""
    for back, match in enumerate(reversed(order)):
        if team in match:
            return back
    return len(order) + 1


def _greedy(matches: list[Pairing]) -> list[Pairing]:
    """Each step: the match with the fewest back-to-backs, then the most-rested teams."""
    order: list[Pairing] = []
    remaining = list(matches)
    while remaining:
        last = set(order[-1]) if order else set()
        best = min(
            remaining,
            key=lambda m: (len(set(m) & last), -min(_rest(order, m[0]), _rest(order, m[1]))),
        )
        remaining.remove(best)
        order.append(best)
    return order


def order_matches(rounds: Sequence[Sequence[Pairing]], *, max_steps: int = 20_000) -> list[Pairing]:
    """A playing order for a match day with no team playing back-to-back, if one exists.

    Depth-first search, trying the most-rested teams first. If there is no such order
    (a lone group of 3 or 4 teams has none) or the search budget runs out, fall back to
    a greedy order that keeps back-to-backs to a minimum. Tip: pass several groups'
    rounds together; interleaving two groups of 4 gives a perfect order.
    """
    matches = [m for rnd in rounds for m in rnd]
    if len(matches) <= 1:
        return matches
    budget = [max_steps]

    def search(order: list[Pairing], remaining: list[Pairing]) -> list[Pairing] | None:
        if not remaining:
            return order
        budget[0] -= 1
        if budget[0] < 0:
            return None
        last = set(order[-1]) if order else set()
        candidates = [m for m in remaining if not (set(m) & last)]
        candidates.sort(key=lambda m: -min(_rest(order, m[0]), _rest(order, m[1])))
        for m in candidates:
            rest_of = list(remaining)
            rest_of.remove(m)
            found = search([*order, m], rest_of)
            if found is not None:
                return found
        return None

    return search([], matches) or _greedy(matches)


def snake_groups(seeded_teams: Sequence[Hashable], groups: int) -> list[list[Hashable]]:
    """Seed 1 to group A, 2 to B, ..., then back: 1,2,3,4 | 4,3,2,1 across groups."""
    if groups < 1:
        raise ValueError("need at least one group")
    result: list[list[Hashable]] = [[] for _ in range(groups)]
    for i, team in enumerate(seeded_teams):
        lap, offset = divmod(i, groups)
        result[offset if lap % 2 == 0 else groups - 1 - offset].append(team)
    return result


class SlotKind(StrEnum):
    GROUP_POSITION = "group_position"  # "A1"
    LEAGUE_POSITION = "league_position"  # "1st"
    WINNER_OF = "winner_of"
    LOSER_OF = "loser_of"


@dataclass(frozen=True, slots=True)
class Slot:
    kind: SlotKind
    position: int | None = None
    group: str | None = None
    match_code: str | None = None

    @property
    def label(self) -> str:
        match self.kind:
            case SlotKind.GROUP_POSITION:
                return f"{self.group}{self.position}"
            case SlotKind.LEAGUE_POSITION:
                return f"League #{self.position}"
            case SlotKind.WINNER_OF:
                return f"Winner {self.match_code}"
            case _:
                return f"Loser {self.match_code}"


@dataclass(frozen=True, slots=True)
class KnockoutFixture:
    code: str  # "QF1", "SF2", "F", "3P"
    stage: str  # "quarter_final", "semi_final", "final", "third_place"
    home: Slot
    away: Slot


def _bracket(seeds: list[Slot], third_place: bool) -> list[KnockoutFixture]:
    """Standard bracket: 8 -> 1v8, 4v5, 2v7, 3v6; 4 -> 1v4, 2v3; 2 -> final."""
    fixtures: list[KnockoutFixture] = []

    def winner(code: str) -> Slot:
        return Slot(SlotKind.WINNER_OF, match_code=code)

    if len(seeds) == 8:
        order = [(0, 7), (3, 4), (1, 6), (2, 5)]
        for i, (h, a) in enumerate(order, start=1):
            fixtures.append(KnockoutFixture(f"QF{i}", "quarter_final", seeds[h], seeds[a]))
        semis = [(winner("QF1"), winner("QF2")), (winner("QF3"), winner("QF4"))]
    elif len(seeds) == 4:
        semis = [(seeds[0], seeds[3]), (seeds[1], seeds[2])]
    else:
        return [KnockoutFixture("F", "final", seeds[0], seeds[1])]
    for i, (h, a) in enumerate(semis, start=1):
        fixtures.append(KnockoutFixture(f"SF{i}", "semi_final", h, a))
    fixtures.append(KnockoutFixture("F", "final", winner("SF1"), winner("SF2")))
    if third_place:
        loser = [Slot(SlotKind.LOSER_OF, match_code=c) for c in ("SF1", "SF2")]
        fixtures.append(KnockoutFixture("3P", "third_place", *loser))
    return fixtures


def knockout_from_league(qualifiers: int, *, third_place: bool = False) -> list[KnockoutFixture]:
    if qualifiers not in (2, 4, 8):
        raise ValueError("qualifiers must be 2, 4 or 8")
    seeds = [Slot(SlotKind.LEAGUE_POSITION, position=i) for i in range(1, qualifiers + 1)]
    return _bracket(seeds, third_place)


# Seed orders that keep teams from the same group apart until the final.
_GROUP_SEEDS: dict[tuple[int, int], list[tuple[int, int]]] = {
    # (groups, qualifiers per group): [(group index, position), ...] in seed order
    (2, 1): [(0, 1), (1, 1)],
    (2, 2): [(0, 1), (1, 1), (0, 2), (1, 2)],
    (4, 1): [(0, 1), (1, 1), (2, 1), (3, 1)],
    (4, 2): [(0, 1), (1, 1), (2, 1), (3, 1), (2, 2), (3, 2), (0, 2), (1, 2)],
}


def knockout_from_groups(
    group_names: Sequence[str], qualifiers_per_group: int, *, third_place: bool = False
) -> list[KnockoutFixture]:
    key = (len(group_names), qualifiers_per_group)
    if key not in _GROUP_SEEDS:
        raise ValueError("supported: 2 groups x 1 or 2 qualifiers, 4 groups x 1 or 2 qualifiers")
    seeds = [
        Slot(SlotKind.GROUP_POSITION, position=pos, group=group_names[g])
        for g, pos in _GROUP_SEEDS[key]
    ]
    return _bracket(seeds, third_place)
