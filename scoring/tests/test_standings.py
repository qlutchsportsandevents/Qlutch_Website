"""Points table and NRR, checked against hand calculations."""

from decimal import Decimal
from fractions import Fraction

import pytest

from scoring import Rules, TieHandling, match_result
from scoring.standings import (
    InningsFigure,
    MatchRecord,
    Outcome,
    PointsSystem,
    compute_standings,
    match_record,
    net_run_rate,
)

from .helpers import Sim


def fig(runs, balls, all_out=False):
    return InningsFigure(runs, balls, all_out)


def test_icc_style_example_all_out_charged_full_quota():
    """A 160/6 (20 ov) beat B 140 all out in 18.3 ov: B is charged the full 20 overs."""
    m = MatchRecord("A", "B", Outcome.WIN, "A", fig(160, 120), fig(140, 111, True), 120)
    a, b = compute_standings(["A", "B"], [m])
    assert a.team == "A"
    assert a.nrr_display == Decimal("1.000")
    assert b.nrr_display == Decimal("-1.000")
    assert (a.balls_faced, a.balls_bowled) == (120, 120)


def test_overs_come_from_balls_not_the_decimal_notation():
    # 150 in 17.3 overs is 150 / 17.5 = 8.5714..., not 150 / 17.3.
    assert net_run_rate(150, 105, 0, 0) == Fraction(150 * 6, 105)


def test_zero_balls_gives_zero_rates():
    assert net_run_rate(0, 0, 0, 0) == 0


def three_team_league():
    return [
        # A 60/2 beat B 50/3
        MatchRecord("A", "B", Outcome.WIN, "A", fig(60, 36), fig(50, 36)),
        # B 45 all out (4.2 ov) lost to C 46/1 (5.1 ov)
        MatchRecord("B", "C", Outcome.WIN, "C", fig(45, 26, True), fig(46, 31)),
        # A 55/4 tied with C 55/5
        MatchRecord("A", "C", Outcome.TIE, None, fig(55, 36), fig(55, 36)),
    ]


def test_hand_calculated_league():
    a, c, b = compute_standings(["A", "B", "C"], three_team_league())
    assert [r.team for r in (a, c, b)] == ["A", "C", "B"]
    assert [r.position for r in (a, c, b)] == [1, 2, 3]
    assert (a.played, a.won, a.lost, a.tied, a.points) == (2, 1, 0, 1, 3)
    assert (c.played, c.won, c.tied, c.points) == (2, 1, 1, 3)
    assert (b.played, b.lost, b.points) == (2, 2, 0)
    # A: 115/72 balls for, 105/72 against = 0.8333
    assert a.nrr_display == Decimal("0.833")
    # B: 95 in 72 balls (all out -> 36), 106 conceded in 67 balls = -1.5759
    assert (b.balls_faced, b.balls_bowled) == (72, 67)
    assert b.nrr_display == Decimal("-1.576")
    # C: 101 in 67 balls, 100 conceded in 72 balls = 0.7114
    assert c.nrr_display == Decimal("0.711")


def test_no_result_gives_points_but_no_nrr():
    m = MatchRecord("A", "B", Outcome.NO_RESULT)
    a, b = compute_standings(["A", "B"], [m])
    assert (a.no_result, a.points, a.balls_faced, a.nrr) == (1, 1, 0, Decimal(0))
    assert b.points == 1


def test_custom_points_system():
    rows = compute_standings(
        ["A", "B", "C"], three_team_league(), PointsSystem(win=4, tie=2, no_result=2, loss=1)
    )
    assert {r.team: r.points for r in rows} == {"A": 6, "C": 6, "B": 2}


def test_head_to_head_breaks_a_points_and_nrr_tie():
    matches = [
        MatchRecord("P", "Q", Outcome.WIN, "P", fig(50, 36), fig(40, 36)),
        MatchRecord("Q", "R", Outcome.WIN, "Q", fig(50, 36), fig(40, 36)),
        MatchRecord("P", "S", Outcome.WIN, "S", fig(40, 36), fig(50, 36)),
    ]
    rows = compute_standings(["Q", "P", "R", "S"], matches)
    assert [r.team for r in rows] == ["S", "P", "Q", "R"]
    assert rows[1].nrr == rows[2].nrr == 0


def test_manual_order_settles_what_head_to_head_cannot():
    cycle = [
        MatchRecord("P", "Q", Outcome.WIN, "P", fig(50, 36), fig(40, 36)),
        MatchRecord("Q", "R", Outcome.WIN, "Q", fig(50, 36), fig(40, 36)),
        MatchRecord("R", "P", Outcome.WIN, "R", fig(50, 36), fig(40, 36)),
    ]
    assert [r.team for r in compute_standings(["P", "Q", "R"], cycle)] == ["P", "Q", "R"]
    ordered = compute_standings(["P", "Q", "R"], cycle, manual_order=["R", "P", "Q"])
    assert [r.team for r in ordered] == ["R", "P", "Q"]


def test_head_to_head_counts_ties_and_no_results():
    matches = [
        MatchRecord("P", "Q", Outcome.TIE, None, fig(40, 36), fig(40, 36)),
        MatchRecord("P", "Q", Outcome.NO_RESULT),
    ]
    rows = compute_standings(["Q", "P"], matches)
    assert [r.team for r in rows] == ["Q", "P"]
    assert rows[0].points == rows[1].points == 2


@pytest.mark.parametrize(
    "kwargs",
    [
        {"outcome": Outcome.WIN, "winner": "Z", "a_batting": fig(1, 1), "b_batting": fig(1, 1)},
        {"outcome": Outcome.TIE, "a_batting": fig(1, 1)},
    ],
)
def test_match_record_validation(kwargs):
    with pytest.raises(ValueError):  # noqa: PT011
        MatchRecord("A", "B", **kwargs)


def test_match_record_from_engine_state():
    s = Sim(Rules(overs_per_innings=1), players=3)
    s.ball(4)
    s.out()
    s.out()  # A 4 all out after 3 balls
    s.ball(5)  # B wins
    rec = match_record(s.state, match_result(s.state))
    assert (rec.outcome, rec.winner, rec.balls_per_innings) == (Outcome.WIN, "B", 6)
    assert rec.a_batting == fig(4, 3, True)
    assert rec.b_batting == fig(5, 1, False)
    top, bottom = compute_standings(["A", "B"], [rec])
    assert top.team == "B"
    # B: 5 off 1 ball = 30 an over; A were all out, so charged all 6 balls: 4 an over.
    assert top.nrr_display == Decimal("26.000")
    assert bottom.nrr_display == Decimal("-26.000")


def test_match_record_tie_after_super_over_uses_regulation_figures():
    s = Sim(Rules(overs_per_innings=1, tie_handling=TieHandling.SUPER_OVER))
    s.ball(3)
    s.dots(5)
    s.ball(3)
    s.dots(5)
    s.six()
    s.dots(5)
    s.dots(6)  # B wins the super over
    rec = match_record(s.state, match_result(s.state))
    assert (rec.outcome, rec.winner) == (Outcome.WIN, "B")
    assert rec.a_batting.runs == rec.b_batting.runs == 3


def test_match_record_shared_tie_and_no_result():
    s = Sim(Rules(overs_per_innings=1, tie_handling=TieHandling.SHARED))
    s.dots(6)
    s.dots(6)
    assert match_record(s.state, match_result(s.state)).outcome is Outcome.TIE
    unfinished = Sim()
    unfinished.ball(1)
    result = match_result(unfinished.state, abandoned=True)
    assert match_record(unfinished.state, result).outcome is Outcome.NO_RESULT
