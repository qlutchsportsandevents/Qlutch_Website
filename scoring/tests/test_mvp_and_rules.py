"""MVP points, rules validation/snapshots, and match setup validation."""

from decimal import Decimal

import pytest

from scoring import BallType, MatchSetup, Rules, TeamSheet, TieHandling
from scoring.mvp import MvpWeights, mvp_points
from scoring.scorecard import PlayerMatchLine


def test_mvp_worked_example():
    line = PlayerMatchLine(
        "p",
        "T",
        batted=True,
        runs=30,
        balls=20,
        fours=2,
        sixes=1,
        legal_balls_bowled=12,
        runs_conceded=15,
        wickets=2,
        dots_bowled=5,
        catches=1,
        run_outs_assist=1,
    )
    pts = mvp_points(line)
    # 30 + 2 + 2 + 0.5 * (30 - 25) + 10 milestone
    assert pts.batting == Decimal("46.5")
    # 2 * 20 + 5 + 0.5 * (18 - 15)
    assert pts.bowling == Decimal("46.5")
    assert pts.fielding == Decimal("13.0")
    assert pts.total == Decimal("106.0")


def test_mvp_slow_innings_loses_points_and_three_wicket_bonus():
    duck = PlayerMatchLine("p", "T", batted=True, runs=0, balls=4)
    assert mvp_points(duck).batting == Decimal("-2.5")
    spell = PlayerMatchLine("p", "T", legal_balls_bowled=6, runs_conceded=3, wickets=3, maidens=0)
    # 3 * 20 + 0.5 * (9 - 3) + 10 bonus
    assert mvp_points(spell).bowling == Decimal("73.0")
    stumper = PlayerMatchLine("p", "T", stumpings=1, run_outs_direct=1)
    assert mvp_points(stumper).total == Decimal("20.0")


def test_mvp_nothing_done_is_zero():
    pts = mvp_points(PlayerMatchLine("p", "T"))
    assert pts.total == Decimal("0.0")


def test_mvp_wides_only_still_counts_as_bowling():
    line = PlayerMatchLine("p", "T", runs_conceded=2, wides=2)
    assert mvp_points(line).bowling == Decimal("-1.0")


def test_mvp_batted_but_faced_nothing():
    line = PlayerMatchLine("p", "T", batted=True)
    assert mvp_points(line).batting == Decimal("0.0")


def test_mvp_weights_round_trip_and_partial_overrides():
    w = MvpWeights(wicket=Decimal("25"), batting_milestone_runs=25)
    assert MvpWeights.from_dict(w.to_dict()) == w
    assert MvpWeights.from_dict(None) == MvpWeights()
    assert MvpWeights.from_dict({"six": 3, "unknown": 1}).six == Decimal("3")


def test_rules_defaults_match_the_qlutch_format():
    r = Rules()
    assert (r.overs_per_innings, r.players_per_side, r.max_legal_balls) == (6, 7, 36)
    assert r.tie_handling is TieHandling.SUPER_OVER


@pytest.mark.parametrize(
    "kwargs",
    [
        {"overs_per_innings": 0},
        {"players_per_side": 1},
        {"balls_per_over": 0},
        {"max_overs_per_bowler": 0},
        {"wide_runs": -1},
        {"retire_at_runs": 0},
        {"super_over_wickets": 0},
    ],
)
def test_invalid_rules(kwargs):
    with pytest.raises(ValueError):  # noqa: PT011
        Rules(**kwargs)


def test_rules_snapshot_round_trip_overrides_and_unknown_keys():
    r = Rules(tie_handling=TieHandling.BOWL_OUT, ball_type=BallType.LEATHER, retire_at_runs=30)
    snapshot = r.to_dict()
    assert snapshot["tie_handling"] == "bowl_out"
    assert Rules.from_dict({**snapshot, "some_future_rule": True}) == r
    assert r.with_overrides({"overs_per_innings": 8}).overs_per_innings == 8
    assert Rules.from_dict({"overs_per_innings": 5}) == Rules(overs_per_innings=5)


A = TeamSheet("A", ("a1", "a2"))
B = TeamSheet("B", ("b1", "b2"))


@pytest.mark.parametrize(
    ("a", "b", "first", "message"),
    [
        (A, TeamSheet("A", ("b1", "b2")), "A", "different"),
        (A, B, "Z", "batting_first"),
        (TeamSheet("A", ("a1",)), B, "A", "at least 2"),
        (TeamSheet("A", ("a1", "a1")), B, "A", "twice"),
        (A, TeamSheet("B", ("a1", "b2")), "A", "both teams"),
    ],
)
def test_invalid_setups(a, b, first, message):
    with pytest.raises(ValueError, match=message):
        MatchSetup(Rules(), a, b, first)


def test_setup_lookups():
    setup = MatchSetup(Rules(), A, B, "B")
    assert setup.sheet("B") is B
    assert setup.other("B") == "A"
    assert setup.other("A") == "B"
