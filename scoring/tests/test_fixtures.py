"""Fixture generation."""

from itertools import combinations, permutations

import pytest

from scoring.fixtures import (
    Slot,
    SlotKind,
    back_to_backs,
    knockout,
    knockout_from_groups,
    knockout_from_league,
    order_matches,
    round_robin,
    snake_groups,
)


@pytest.mark.parametrize("n", range(2, 11))
def test_round_robin_every_pair_meets_exactly_once(n):
    teams = [f"T{i}" for i in range(n)]
    rounds = round_robin(teams)
    played = [frozenset(m) for rnd in rounds for m in rnd]
    assert sorted(played, key=sorted) == sorted(
        (frozenset(p) for p in combinations(teams, 2)), key=sorted
    )
    assert len(rounds) == (n - 1 if n % 2 == 0 else n)
    for rnd in rounds:
        in_round = [t for m in rnd for t in m]
        assert len(in_round) == len(set(in_round))  # nobody plays twice in a round


def test_double_round_robin_reverses_listing():
    rounds = round_robin(["A", "B", "C", "D"], double=True)
    assert len(rounds) == 6
    assert rounds[3] == [(b, a) for a, b in rounds[0]]


def test_round_robin_edge_cases():
    assert round_robin(["A"]) == []
    with pytest.raises(ValueError, match="unique"):
        round_robin(["A", "A"])


@pytest.mark.parametrize("n", range(5, 9))
def test_match_order_avoids_back_to_back(n):
    teams = [f"T{i}" for i in range(n)]
    rounds = round_robin(teams)
    order = order_matches(rounds)
    assert sorted(order) == sorted(m for rnd in rounds for m in rnd)
    assert back_to_backs(order) == 0


def test_two_groups_of_four_interleave_with_no_back_to_back():
    """Qlutch's 8-team format: play both groups on the same day."""
    group_a = round_robin(["A1", "A2", "A3", "A4"])
    group_b = round_robin(["B1", "B2", "B3", "B4"])
    order = order_matches([*group_a, *group_b])
    assert len(order) == 12
    assert back_to_backs(order) == 0


@pytest.mark.parametrize("n", [3, 4])
def test_a_lone_small_group_gets_the_fewest_possible_back_to_backs(n):
    """No perfect order exists; the fallback must match the brute-force minimum."""
    rounds = round_robin([f"T{i}" for i in range(n)])
    matches = [m for rnd in rounds for m in rnd]
    best = min(back_to_backs(p) for p in permutations(matches))
    order = order_matches(rounds)
    assert sorted(order) == sorted(matches)
    assert back_to_backs(order) == best


def test_match_order_falls_back_when_search_budget_runs_out():
    rounds = round_robin(["A", "B", "C", "D", "E", "F"])
    order = order_matches(rounds, max_steps=1)
    assert sorted(order) == sorted(m for rnd in rounds for m in rnd)


def test_match_order_trivial():
    assert order_matches([]) == []
    assert order_matches([[("A", "B")]]) == [("A", "B")]


def test_snake_groups():
    assert snake_groups(list(range(1, 9)), 2) == [[1, 4, 5, 8], [2, 3, 6, 7]]
    assert snake_groups(list(range(1, 7)), 3) == [[1, 6], [2, 5], [3, 4]]
    with pytest.raises(ValueError, match="group"):
        snake_groups([1], 0)


def labels(fixtures):
    return [(f.code, f.home.label, f.away.label) for f in fixtures]


def test_two_groups_two_qualifiers_cross_over_semis():
    assert labels(knockout_from_groups(["A", "B"], 2)) == [
        ("SF1", "A1", "B2"),
        ("SF2", "B1", "A2"),
        ("F", "Winner SF1", "Winner SF2"),
    ]


def test_third_place_playoff():
    fixtures = knockout_from_groups(["A", "B"], 2, third_place=True)
    assert labels(fixtures)[-1] == ("3P", "Loser SF1", "Loser SF2")
    assert fixtures[-1].stage == "third_place"


def test_four_groups_two_qualifiers_keep_groups_apart():
    fixtures = knockout_from_groups(["A", "B", "C", "D"], 2)
    assert labels(fixtures)[:4] == [
        ("QF1", "A1", "B2"),
        ("QF2", "D1", "C2"),
        ("QF3", "B1", "A2"),
        ("QF4", "C1", "D2"),
    ]
    assert labels(fixtures)[4:] == [
        ("SF1", "Winner QF1", "Winner QF2"),
        ("SF2", "Winner QF3", "Winner QF4"),
        ("F", "Winner SF1", "Winner SF2"),
    ]


def test_group_winners_only():
    assert labels(knockout_from_groups(["A", "B"], 1)) == [("F", "A1", "B1")]
    assert labels(knockout_from_groups(["A", "B", "C", "D"], 1))[:2] == [
        ("SF1", "A1", "D1"),
        ("SF2", "B1", "C1"),
    ]


def test_unsupported_group_shapes():
    with pytest.raises(ValueError, match="supported"):
        knockout_from_groups(["A", "B", "C"], 2)


def test_league_knockouts():
    assert labels(knockout_from_league(2)) == [("F", "League #1", "League #2")]
    assert labels(knockout_from_league(4))[:2] == [
        ("SF1", "League #1", "League #4"),
        ("SF2", "League #2", "League #3"),
    ]
    assert len(knockout_from_league(8)) == 7
    with pytest.raises(ValueError, match="qualifiers"):
        knockout_from_league(3)


def test_knockout_byes_go_to_the_best_seeds():
    assert labels(knockout(6)) == [
        ("QF1", "League #4", "League #5"),
        ("QF2", "League #3", "League #6"),
        ("SF1", "League #1", "Winner QF1"),
        ("SF2", "League #2", "Winner QF2"),
        ("F", "Winner SF1", "Winner SF2"),
    ]
    # One semi-final, so there's nobody for its loser to play for third place.
    assert labels(knockout(3, third_place=True)) == [
        ("SF1", "League #2", "League #3"),
        ("F", "League #1", "Winner SF1"),
    ]


@pytest.mark.parametrize("n", range(2, 33))
def test_every_knockout_leaves_one_team(n):
    fixtures = knockout(n)
    assert len(fixtures) == n - 1
    assert len({f.code for f in fixtures}) == n - 1
    slots = [slot for f in fixtures for slot in (f.home, f.away)]
    assert len(set(slots)) == len(slots)
    seeds = [s.position for s in slots if s.kind is SlotKind.LEAGUE_POSITION]
    assert sorted(seeds) == list(range(1, n + 1))
    # Every feeder is played before the match it feeds.
    seen = set()
    for f in fixtures:
        assert {s.match_code for s in (f.home, f.away) if s.match_code} <= seen
        seen.add(f.code)


@pytest.mark.parametrize("n", [1, 33])
def test_knockout_size_limits(n):
    with pytest.raises(ValueError, match="2 to 32"):
        knockout(n)


def test_slot_labels():
    assert Slot(SlotKind.LOSER_OF, match_code="SF2").label == "Loser SF2"
