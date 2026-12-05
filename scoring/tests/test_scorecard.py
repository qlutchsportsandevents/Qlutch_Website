"""Display helpers, dismissal text, partnerships, fall of wickets, per-player match lines."""

from decimal import Decimal

import pytest

from scoring import BallEvent, EventKind, Extra, Rules, Wicket, WicketType
from scoring.scorecard import (
    ball_mark,
    dismissal_text,
    economy,
    overs_text,
    player_match_lines,
    run_rate,
    strike_rate,
)
from scoring.state import BatterLine, BatterStatus

from .helpers import Sim

W = WicketType
RULES = Rules()


@pytest.mark.parametrize(
    ("event", "mark"),
    [
        (BallEvent(), "0"),
        (BallEvent(runs=4, boundary=True), "4"),
        (BallEvent(extra=Extra.WIDE), "1wd"),
        (BallEvent(extra=Extra.WIDE, extra_runs=4), "5wd"),
        (BallEvent(extra=Extra.NO_BALL), "nb"),
        (BallEvent(extra=Extra.NO_BALL, runs=6), "nb6"),
        (BallEvent(extra=Extra.NO_BALL, extra_runs=2), "nb2b"),
        (BallEvent(extra=Extra.NO_BALL, extra_runs=1, no_ball_extra=Extra.LEG_BYE), "nb1lb"),
        (BallEvent(extra=Extra.BYE, extra_runs=2), "2b"),
        (BallEvent(extra=Extra.LEG_BYE, extra_runs=1), "1lb"),
        (BallEvent(wicket=Wicket(W.BOWLED, "a1")), "W"),
        (BallEvent(runs=1, wicket=Wicket(W.RUN_OUT, "a1")), "1+W"),
        (BallEvent(extra=Extra.WIDE, wicket=Wicket(W.STUMPED, "a1")), "1wd+W"),
        (BallEvent(kind=EventKind.PENALTY, penalty_runs=5), ""),
    ],
)
def test_ball_marks(event, mark):
    assert ball_mark(event, RULES) == mark


@pytest.mark.parametrize(("balls", "text"), [(0, "0"), (5, "0.5"), (6, "1"), (33, "5.3")])
def test_overs_text(balls, text):
    assert overs_text(balls) == text


def test_rates():
    assert strike_rate(15, 10) == Decimal("150.00")
    assert strike_rate(1, 3) == Decimal("33.33")
    assert strike_rate(0, 0) is None
    assert economy(10, 9) == Decimal("6.67")
    assert economy(5, 0) is None
    assert run_rate(45, 33) == Decimal("8.18")


NAMES = {"a1": "Arun", "b1": "Bala", "b2": "Kiran", "b3": "Dev"}


def name(p):
    return NAMES[p]


def line(kind=None, bowler=None, fielders=(), status=BatterStatus.OUT):
    wicket = Wicket(kind, "a1", fielders) if kind else None
    return BatterLine("a1", 1, status=status, wicket=wicket, bowler=bowler)


@pytest.mark.parametrize(
    ("batter", "text"),
    [
        (line(status=BatterStatus.BATTING), "not out"),
        (line(W.BOWLED, "b1"), "b Bala"),
        (line(W.LBW, "b1"), "lbw b Bala"),
        (line(W.HIT_WICKET, "b1"), "hit wicket b Bala"),
        (line(W.STUMPED, "b1", ("b2",)), "st Kiran b Bala"),
        (line(W.CAUGHT, "b1", ("b2",)), "c Kiran b Bala"),
        (line(W.CAUGHT, "b1", ("b1",)), "c & b Bala"),
        (line(W.RUN_OUT), "run out"),
        (line(W.RUN_OUT, None, ("b2", "b3")), "run out (Kiran/Dev)"),
        (line(W.OBSTRUCTING_FIELD), "obstructing the field"),
        (line(W.HIT_BALL_TWICE), "hit the ball twice"),
        (line(W.TIMED_OUT), "timed out"),
        (line(W.RETIRED_HURT, status=BatterStatus.RETIRED), "retired hurt"),
        (line(W.RETIRED_NOT_OUT, status=BatterStatus.RETIRED), "retired not out"),
        (line(W.RETIRED_OUT), "retired out"),
    ],
)
def test_dismissal_text(batter, text):
    assert dismissal_text(batter, name) == text


def test_dismissal_text_of_a_batter_with_no_wicket_who_is_not_batting():
    assert dismissal_text(line(status=BatterStatus.OUT)) == ""


def test_partnerships_and_fall_of_wickets():
    s = Sim()
    s.balls(1, 4)  # a1 1, a2 4
    s.out()  # a2 bowled: wicket 1 at 5
    s.balls(2, 1)  # a3 2, a3 1 -> a1 on strike
    s.out()  # a1 out: wicket 2 at 8
    first, second = s.inn.partnerships
    assert (first.batters, first.runs, first.balls) == (("a1", "a2"), 5, 3)
    assert first.contributions == {"a1": 1, "a2": 4}
    assert first.ended_by_wicket == 1
    assert (second.batters, second.runs, second.balls) == (("a3", "a1"), 3, 3)
    assert second.ended_by_wicket == 2
    assert [(f.number, f.runs, f.player) for f in s.inn.fall_of_wickets] == [
        (1, 5, "a2"),
        (2, 8, "a1"),
    ]


def test_partnership_includes_extras():
    s = Sim()
    s.wide()
    s.ball(2)
    assert s.inn.partnerships[0].runs == 3
    assert s.inn.partnerships[0].balls == 1


def test_player_match_lines_cover_both_xis_and_skip_super_overs():
    s = Sim(Rules(overs_per_innings=1))
    s.four()
    s.ball(2)
    s.out(W.CAUGHT, fielders=("b5",))
    s.dots(3)
    # B chases 6 off 6 and ties at 6
    s.ball(6)
    s.dots(4)
    s.run_out(0, player="b1", fielders=("a3",))
    assert s.inn.is_super_over
    s.six()  # super-over runs must not reach player lines
    lines = player_match_lines(s.state)
    assert len(lines) == 14
    a1 = lines["a1"]
    assert (a1.batted, a1.runs, a1.balls, a1.fours, a1.out) == (True, 6, 3, 1, True)
    b1 = lines["b1"]
    assert (b1.legal_balls_bowled, b1.runs_conceded, b1.wickets, b1.dots_bowled) == (6, 6, 1, 4)
    assert (b1.batted, b1.runs, b1.out) == (True, 6, True)
    assert lines["b5"].catches == 1
    assert lines["a3"].run_outs_direct == 1
    assert lines["a7"].batted is False
    assert lines["a7"].legal_balls_bowled == 0
