"""Runs, boundaries, overthrows and every kind of extra, under default and gully rules."""

import pytest

from scoring import BallEvent, Extra, Rules
from scoring import errors as E

from .helpers import Sim


@pytest.mark.parametrize("runs", [0, 1, 2, 3, 4, 5, 6])
def test_runs_off_the_bat_credit_batter_bowler_and_team(runs):
    s = Sim()
    s.ball(runs)
    assert s.inn.runs == runs
    assert s.batter("a1").runs == runs
    assert s.batter("a1").balls == 1
    assert s.bowler("b1").runs == runs
    assert s.bowler("b1").legal_balls == 1
    assert s.inn.legal_balls == 1


def test_dot_ball_counts_for_batter_and_bowler():
    s = Sim()
    s.ball(0)
    assert s.batter("a1").dots == 1
    assert s.bowler("b1").dots == 1


def test_boundaries_count_fours_and_sixes_but_all_run_four_does_not():
    s = Sim()
    s.four()
    s.six()
    s.ball(4)  # all run
    a1 = s.batter("a1")
    assert (a1.runs, a1.fours, a1.sixes) == (14, 1, 1)
    assert (s.bowler("b1").fours, s.bowler("b1").sixes) == (1, 1)


def test_overthrows_go_to_the_batter_and_are_not_a_boundary():
    s = Sim()
    s.ball(6)  # 2 run + 4 overthrows: six runs, not a "six"
    assert s.batter("a1").runs == 6
    assert s.batter("a1").sixes == 0
    assert s.inn.striker == "a1"  # even runs, no crossing


def test_seven_runs_is_the_maximum():
    s = Sim()
    s.ball(7)
    assert s.inn.runs == 7
    s.rejects(E.INVALID_RUNS, runs=8)
    s.rejects(E.INVALID_RUNS, runs=-1)


class TestWides:
    def test_wide_adds_one_and_is_rebowled(self):
        s = Sim()
        s.wide()
        assert s.inn.runs == 1
        assert s.inn.extras.wides == 1
        assert s.inn.legal_balls == 0
        assert s.batter("a1").balls == 0
        b1 = s.bowler("b1")
        assert (b1.runs, b1.wides, b1.legal_balls, b1.dots) == (1, 1, 0, 0)

    def test_runs_on_a_wide_are_wides_and_rotate_strike(self):
        s = Sim()
        s.wide(1)
        assert s.inn.runs == 2
        assert s.inn.extras.wides == 2
        assert s.batter("a1").runs == 0
        assert s.inn.striker == "a2"

    def test_wide_to_the_boundary_is_five_wides_with_no_crossing(self):
        s = Sim()
        s.wide(4, boundary=True)
        assert s.inn.runs == 5
        assert s.inn.striker == "a1"

    def test_no_runs_off_the_bat_on_a_wide(self):
        s = Sim()
        s.rejects(E.INVALID_RUNS, extra=Extra.WIDE, runs=1)

    def test_over_needs_six_legal_balls_despite_wides(self):
        s = Sim()
        s.dots(5)
        s.wide()
        assert s.inn.balls_this_over == 5
        s.ball(0)
        assert s.inn.legal_balls == 6
        assert s.inn.balls_this_over == 0

    def test_gully_rule_wide_counts_as_a_ball_and_gives_no_run(self):
        s = Sim(Rules(wide_runs=0, wide_rebowl=False))
        s.wide()
        assert s.inn.runs == 0
        assert s.inn.legal_balls == 1
        assert s.batter("a1").balls == 0  # still not a ball faced
        b1 = s.bowler("b1")
        assert (b1.legal_balls, b1.wides, b1.dots) == (1, 1, 1)

    def test_two_run_wide_rule(self):
        s = Sim(Rules(wide_runs=2))
        s.wide()
        assert s.inn.runs == 2


class TestNoBalls:
    def test_no_ball_adds_one_is_rebowled_and_counts_as_faced(self):
        s = Sim()
        s.no_ball()
        assert s.inn.runs == 1
        assert s.inn.extras.no_balls == 1
        assert s.inn.legal_balls == 0
        assert s.batter("a1").balls == 1
        b1 = s.bowler("b1")
        assert (b1.runs, b1.no_balls, b1.legal_balls) == (1, 1, 0)

    def test_runs_off_the_bat_on_a_no_ball_go_to_batter_and_bowler(self):
        s = Sim()
        s.no_ball(6, boundary=True)
        assert s.inn.runs == 7
        assert s.batter("a1").runs == 6
        assert s.batter("a1").sixes == 1
        assert s.bowler("b1").runs == 7
        assert s.inn.extras.no_balls == 1

    def test_byes_off_a_no_ball_are_byes_not_charged_to_bowler(self):
        s = Sim()
        s.no_ball(extra_runs=2, no_ball_extra=Extra.BYE)
        assert s.inn.runs == 3
        assert s.inn.extras.byes == 2
        assert s.inn.extras.no_balls == 1
        assert s.bowler("b1").runs == 1
        assert s.inn.striker == "a1"  # two runs: no change

    def test_leg_byes_off_a_no_ball(self):
        s = Sim()
        s.no_ball(extra_runs=1, no_ball_extra=Extra.LEG_BYE)
        assert s.inn.extras.leg_byes == 1
        assert s.inn.striker == "a2"

    def test_cannot_have_bat_runs_and_byes_on_one_no_ball(self):
        Sim().rejects(E.INVALID_RUNS, extra=Extra.NO_BALL, runs=1, extra_runs=1)

    def test_no_ball_extra_must_be_bye_or_leg_bye(self):
        Sim().rejects(E.INVALID_EXTRA, extra=Extra.NO_BALL, no_ball_extra=Extra.WIDE)

    def test_gully_rule_no_ball_counts_as_a_ball(self):
        s = Sim(Rules(no_ball_rebowl=False, no_ball_runs=2))
        s.no_ball()
        assert s.inn.runs == 2
        assert s.inn.legal_balls == 1


class TestByes:
    def test_byes_are_extras_not_charged_to_bowler_but_a_ball_faced(self):
        s = Sim()
        s.bye(2)
        assert s.inn.extras.byes == 2
        assert s.batter("a1").runs == 0
        assert s.batter("a1").balls == 1
        assert s.bowler("b1").runs == 0
        assert s.bowler("b1").dots == 1
        assert s.inn.legal_balls == 1

    def test_four_byes(self):
        s = Sim()
        s.bye(4, boundary=True)
        assert s.inn.runs == 4
        assert s.inn.striker == "a1"

    def test_leg_byes(self):
        s = Sim()
        s.leg_bye(1)
        assert s.inn.extras.leg_byes == 1
        assert s.inn.striker == "a2"

    def test_bye_needs_a_run(self):
        Sim().rejects(E.INVALID_EXTRA, extra=Extra.BYE)

    def test_no_bat_runs_on_a_bye(self):
        Sim().rejects(E.INVALID_RUNS, extra=Extra.LEG_BYE, extra_runs=1, runs=1)

    def test_extra_runs_need_an_extra_type(self):
        Sim().rejects(E.INVALID_EXTRA, extra_runs=1)


class TestBoundaryValidation:
    @pytest.mark.parametrize(
        "kwargs",
        [
            {"runs": 3, "boundary": True},
            {"runs": 0, "boundary": True},
            {"extra": Extra.BYE, "extra_runs": 6, "boundary": True},
            {"extra": Extra.WIDE, "extra_runs": 3, "boundary": True},
        ],
    )
    def test_invalid_boundaries(self, kwargs):
        Sim().rejects(E.INVALID_BOUNDARY, **kwargs)


def test_penalty_runs_cannot_ride_on_a_delivery():
    Sim().rejects(E.INVALID_PENALTY, penalty_runs=5)


def test_team_total_equals_batter_runs_plus_extras():
    s = Sim()
    s.balls(1, 2, 4)
    s.wide(2)
    s.no_ball(1)
    s.bye(1)
    s.leg_bye(2)
    batter_runs = sum(b.runs for b in s.inn.batters.values())
    assert s.inn.runs == batter_runs + s.inn.extras.total


def test_event_without_striker_or_bowler_is_refused():
    s = Sim()
    s.rejects(E.MISSING_PLAYER, ev=BallEvent(striker="a1", non_striker="a2"))
