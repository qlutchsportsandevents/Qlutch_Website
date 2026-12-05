"""Every dismissal type, where it is legal, who gets credit, and where the new batter goes."""

import pytest

from scoring import BallEvent, End, EventKind, Extra, Rules, Wicket, WicketType, next_ball
from scoring import errors as E
from scoring.state import BatterStatus

from .helpers import Sim

W = WicketType


class TestBowlerCreditedDismissals:
    @pytest.mark.parametrize("kind", [W.BOWLED, W.LBW, W.HIT_WICKET, W.CAUGHT, W.STUMPED])
    def test_credited_to_bowler_and_fall_of_wicket(self, kind):
        s = Sim()
        s.ball(1)
        s.ball(2)
        s.out(kind)
        a2 = s.inn.batters["a2"]
        assert a2.status is BatterStatus.OUT
        assert a2.bowler == "b1"
        assert a2.balls == 2
        assert s.inn.bowlers["b1"].wickets == 1
        assert s.inn.wickets == 1
        fow = s.inn.fall_of_wickets[0]
        assert (fow.number, fow.runs, fow.player, fow.legal_balls) == (1, 3, "a2", 3)

    def test_caught_credits_the_catcher(self):
        s = Sim()
        s.out(W.CAUGHT, fielders=("b5",))
        assert s.inn.fielding["b5"].catches == 1

    def test_caught_and_bowled(self):
        s = Sim()
        s.out(W.CAUGHT, fielders=("b1",))
        assert s.inn.fielding["b1"].catches == 1

    def test_stumping_credits_the_keeper(self):
        s = Sim()
        s.out(W.STUMPED, fielders=("b7",))
        assert s.inn.fielding["b7"].stumpings == 1

    @pytest.mark.parametrize("kind", [W.CAUGHT, W.STUMPED])
    def test_fielder_required(self, kind):
        s = Sim()
        ev = s.fill()
        s.rejects(E.FIELDER_REQUIRED, ev=_with_wicket(ev, Wicket(kind, "a1")))

    def test_fielder_must_be_in_fielding_xi(self):
        s = Sim()
        ev = s.fill()
        s.rejects(E.FIELDER_NOT_IN_XI, ev=_with_wicket(ev, Wicket(W.CAUGHT, "a1", ("a5",))))

    @pytest.mark.parametrize("kind", [W.BOWLED, W.CAUGHT, W.LBW, W.HIT_BALL_TWICE])
    def test_only_the_striker(self, kind):
        s = Sim()
        ev = s.fill()
        s.rejects(E.WICKET_WRONG_BATTER, ev=_with_wicket(ev, Wicket(kind, "a2", ("b2",))))

    def test_no_runs_when_bowled(self):
        s = Sim()
        ev = s.fill(runs=1)
        s.rejects(E.WICKET_WITH_RUNS, ev=_with_wicket(ev, Wicket(W.BOWLED, "a1")))

    def test_no_leg_byes_with_lbw(self):
        s = Sim()
        ev = s.fill(extra=Extra.LEG_BYE, extra_runs=1)
        s.rejects(E.WICKET_WITH_RUNS, ev=_with_wicket(ev, Wicket(W.LBW, "a1")))


class TestNewBatter:
    def test_new_batter_takes_strike_after_a_wicket(self):
        s = Sim()
        s.out()
        nb = next_ball(s.state)
        assert nb.vacancies == ("striker",)
        assert nb.non_striker == "a2"
        s.ball(0)
        assert s.inn.batters["a3"].balls == 1
        assert s.inn.batters["a3"].position == 3

    def test_wicket_on_last_ball_of_over_new_batter_at_non_strikers_end(self):
        s = Sim()
        s.dots(5)
        s.out()
        nb = next_ball(s.state)
        assert nb.striker == "a2"
        assert nb.vacancies == ("non_striker",)

    def test_choose_any_available_batter(self):
        s = Sim()
        s.out()
        s.ball(0, new="a6")
        assert "a6" in s.inn.batters
        assert "a3" not in s.inn.batters

    def test_dismissed_batter_cannot_return(self):
        s = Sim()
        s.out()
        s.rejects(E.BATTER_NOT_AVAILABLE, striker="a1", non_striker="a2")

    def test_both_batters_cannot_change(self):
        s = Sim()
        s.out()
        s.rejects(E.CREASE_MISMATCH, striker="a3", non_striker="a4")

    def test_no_new_batter_without_a_vacancy(self):
        s = Sim()
        s.ball(0)
        s.rejects(E.CREASE_MISMATCH, striker="a3", non_striker="a2")


class TestRunOuts:
    def test_run_out_non_striker_with_runs_completed(self):
        s = Sim()
        s.run_out(1, player="a2", fielders=("b3",))
        assert s.inn.runs == 1
        assert s.inn.batters["a1"].runs == 1
        assert s.inn.batters["a2"].status is BatterStatus.OUT
        assert s.inn.batters["a2"].bowler is None  # not credited to bowler
        assert s.inn.bowlers["b1"].wickets == 0
        assert s.inn.fielding["b3"].run_outs_direct == 1

    def test_run_out_striker_going_for_second_at_strikers_end(self):
        s = Sim()
        s.run_out(1, player="a1", end=End.STRIKER)
        # After one run a1 was at the non-striker's end; broken at the striker's end.
        assert s.inn.striker is None
        assert s.inn.non_striker == "a2"

    def test_run_out_at_non_strikers_end_without_crossing(self):
        s = Sim()
        s.run_out(0, player="a2", end=End.NON_STRIKER)
        assert s.inn.striker == "a1"
        assert s.inn.non_striker is None

    def test_run_out_with_runs_no_end_given_uses_crossed_position(self):
        s = Sim()
        s.run_out(1, player="a1")
        assert s.inn.striker == "a2"
        assert s.inn.non_striker is None

    def test_run_out_end_already_correct(self):
        s = Sim()
        s.run_out(0, player="a1", end=End.STRIKER)
        assert s.inn.striker is None

    def test_run_out_end_moves_striker_to_non_strikers_end(self):
        s = Sim()
        s.run_out(0, player="a1", end=End.NON_STRIKER)
        assert s.inn.striker == "a2"
        assert s.inn.non_striker is None

    def test_run_out_assisted(self):
        s = Sim()
        s.run_out(0, player="a1", fielders=("b2", "b7"))
        assert s.inn.fielding["b2"].run_outs_assist == 1
        assert s.inn.fielding["b7"].run_outs_assist == 1

    def test_run_out_off_a_wide(self):
        s = Sim()
        s.run_out(player="a2", extra=Extra.WIDE, extra_runs=1)
        assert s.inn.runs == 2
        assert s.inn.legal_balls == 0
        assert s.inn.wickets == 1

    def test_run_out_off_a_no_ball(self):
        s = Sim()
        s.run_out(1, player="a1", extra=Extra.NO_BALL)
        assert s.inn.runs == 2
        assert s.inn.wickets == 1

    def test_run_out_player_must_be_batting(self):
        s = Sim()
        ev = s.fill()
        s.rejects(E.WICKET_WRONG_BATTER, ev=_with_wicket(ev, Wicket(W.RUN_OUT, "a5")))


class TestExtrasLegality:
    @pytest.mark.parametrize("kind", [W.BOWLED, W.CAUGHT, W.LBW])
    def test_not_out_off_a_wide(self, kind):
        s = Sim()
        ev = s.fill(extra=Extra.WIDE)
        s.rejects(E.WICKET_NOT_ALLOWED, ev=_with_wicket(ev, Wicket(kind, "a1", ("b2",))))

    def test_stumped_off_a_wide(self):
        s = Sim()
        s.out(W.STUMPED, extra=Extra.WIDE)
        assert s.inn.runs == 1
        assert s.inn.bowlers["b1"].wickets == 1
        assert s.inn.legal_balls == 0

    def test_hit_wicket_off_a_wide(self):
        s = Sim()
        s.out(W.HIT_WICKET, extra=Extra.WIDE)
        assert s.inn.wickets == 1

    @pytest.mark.parametrize("kind", [W.BOWLED, W.CAUGHT, W.LBW, W.STUMPED, W.HIT_WICKET])
    def test_not_out_off_a_no_ball(self, kind):
        s = Sim()
        ev = s.fill(extra=Extra.NO_BALL)
        s.rejects(E.WICKET_NOT_ALLOWED, ev=_with_wicket(ev, Wicket(kind, "a1", ("b2",))))

    def test_hit_ball_twice_off_a_no_ball_is_out(self):
        s = Sim()
        s.out(W.HIT_BALL_TWICE, extra=Extra.NO_BALL)
        assert s.inn.wickets == 1
        assert s.inn.bowlers["b1"].wickets == 0

    def test_obstructing_the_field_either_batter_runs_count(self):
        s = Sim()
        s.out(W.OBSTRUCTING_FIELD, player="a2", runs=1)
        assert s.inn.runs == 1
        assert s.inn.batters["a2"].status is BatterStatus.OUT


class TestFreeHit:
    def test_delivery_after_a_no_ball_is_a_free_hit(self):
        s = Sim()
        s.no_ball()
        assert next_ball(s.state).free_hit
        s.rejects(E.WICKET_NOT_ALLOWED, ev=_with_wicket(s.fill(), Wicket(W.BOWLED, "a1")))
        s.ball(0)
        assert not next_ball(s.state).free_hit

    def test_run_out_allowed_on_a_free_hit(self):
        s = Sim()
        s.no_ball()
        s.run_out(1, player="a1")
        assert s.inn.wickets == 1
        assert s.inn.deliveries[-1].free_hit

    def test_free_hit_carries_over_a_wide(self):
        s = Sim()
        s.no_ball()
        s.wide()
        assert next_ball(s.state).free_hit

    def test_free_hit_carries_over_another_no_ball(self):
        s = Sim()
        s.no_ball()
        s.no_ball(4, boundary=True)
        assert next_ball(s.state).free_hit

    def test_free_hit_called_wide_allows_only_what_both_laws_allow(self):
        s = Sim()
        s.no_ball()
        ev = s.fill(extra=Extra.WIDE)
        s.rejects(E.WICKET_NOT_ALLOWED, ev=_with_wicket(ev, Wicket(W.STUMPED, "a1", ("b7",))))
        s.run_out(player="a1", extra=Extra.WIDE)

    def test_free_hit_can_be_turned_off(self):
        s = Sim(Rules(free_hit=False))
        s.no_ball()
        assert not next_ball(s.state).free_hit
        s.out(W.BOWLED)


class TestRetirementsAndTimedOut:
    def test_retired_hurt_is_not_a_wicket_and_may_return(self):
        s = Sim()
        s.ball(4)
        s.retire(W.RETIRED_HURT, "a1")
        assert s.inn.wickets == 0
        assert s.inn.fall_of_wickets == []
        assert s.inn.batters["a1"].status is BatterStatus.RETIRED
        s.ball(0, new="a3")
        s.out()  # a3 out
        assert "a1" in next_ball(s.state).available_batters
        s.ball(0, new="a1")
        a1 = s.inn.batters["a1"]
        assert a1.returned
        assert a1.runs == 4
        assert a1.balls == 2

    def test_retired_hurt_cannot_return_when_rule_off(self):
        s = Sim(Rules(retired_may_return=False))
        s.ball(0)
        s.retire(W.RETIRED_HURT, "a1")
        assert "a1" not in next_ball(s.state).available_batters

    def test_retired_out_is_a_wicket(self):
        s = Sim()
        s.ball(0)
        s.retire(W.RETIRED_OUT, "a2")
        assert s.inn.wickets == 1
        assert s.inn.batters["a2"].status is BatterStatus.OUT
        assert s.inn.bowlers["b1"].wickets == 0

    def test_retirement_mid_over_with_a_wide(self):
        s = Sim()
        s.wide()
        s.retire(W.RETIRED_HURT, "a1")
        s.ball(0)
        assert s.inn.balls_this_over == 1

    def test_retirement_closes_partnership_but_not_fall_of_wicket(self):
        s = Sim()
        s.ball(2)
        s.retire(W.RETIRED_HURT, "a1")
        p = s.inn.partnerships[0]
        assert not p.active
        assert p.ended_by_wicket is None

    def test_retirement_must_name_a_batter_at_the_crease(self):
        s = Sim()
        s.ball(0)
        s.rejects(
            E.INVALID_RETIREMENT,
            ev=BallEvent(kind=EventKind.RETIREMENT, wicket=Wicket(W.RETIRED_HURT, "a5")),
        )

    def test_retirement_needs_a_retirement_type(self):
        s = Sim()
        s.ball(0)
        s.rejects(
            E.INVALID_RETIREMENT,
            ev=BallEvent(kind=EventKind.RETIREMENT, wicket=Wicket(W.BOWLED, "a1")),
        )

    def test_timed_out_is_the_incoming_batter(self):
        s = Sim()
        s.out()
        s.timed_out("a3")
        a3 = s.inn.batters["a3"]
        assert a3.status is BatterStatus.OUT
        assert a3.balls == 0
        assert s.inn.wickets == 2
        assert next_ball(s.state).vacancies == ("striker",)
        s.ball(0)
        assert "a4" in s.inn.batters

    def test_timed_out_needs_a_vacancy(self):
        s = Sim()
        s.ball(0)
        s.rejects(
            E.INVALID_TIMED_OUT,
            ev=BallEvent(kind=EventKind.TIMED_OUT, wicket=Wicket(W.TIMED_OUT, "a3")),
        )

    def test_timed_out_player_must_be_available(self):
        s = Sim()
        s.out()
        s.rejects(
            E.INVALID_TIMED_OUT,
            ev=BallEvent(kind=EventKind.TIMED_OUT, wicket=Wicket(W.TIMED_OUT, "a1")),
        )

    def test_timed_out_needs_timed_out_wicket(self):
        s = Sim()
        s.out()
        s.rejects(E.INVALID_TIMED_OUT, ev=BallEvent(kind=EventKind.TIMED_OUT))

    def test_retirement_type_cannot_ride_on_a_delivery(self):
        s = Sim()
        ev = s.fill()
        s.rejects(E.WICKET_NOT_ALLOWED, ev=_with_wicket(ev, Wicket(W.RETIRED_HURT, "a1")))


class TestRetireAtRuns:
    def test_batter_retires_on_reaching_the_limit(self):
        s = Sim(Rules(retire_at_runs=10))
        s.six()
        s.four()
        a1 = s.inn.batters["a1"]
        assert a1.status is BatterStatus.RETIRED
        assert a1.retired_by_rule
        assert a1.wicket.kind is W.RETIRED_NOT_OUT
        assert s.inn.wickets == 0
        assert next_ball(s.state).vacancies == ("striker",)

    def test_non_striker_reaching_limit_after_a_single(self):
        s = Sim(Rules(retire_at_runs=5))
        s.four()
        s.ball(1)  # a1 has 5 and crossed to the non-striker's end
        assert s.inn.non_striker is None
        assert s.inn.striker == "a2"

    def test_retired_batter_returns_only_when_nobody_fresh_is_left(self):
        s = Sim(Rules(retire_at_runs=6), players=3)
        s.six()  # a1 retires; a3 comes in
        assert "a1" not in next_ball(s.state).available_batters
        s.ball(0, new="a3")
        s.out()  # a3 out: nobody fresh left, so a1 may return
        assert next_ball(s.state).available_batters == ("a1",)
        s.ball(0)
        s.six()  # a1 returned: no second retirement
        assert s.inn.batters["a1"].status is BatterStatus.BATTING
        assert s.inn.batters["a1"].runs == 12

    def test_no_retirement_when_nobody_can_replace(self):
        s = Sim(Rules(retire_at_runs=4), players=2)
        s.four()
        assert s.inn.batters["a1"].status is BatterStatus.BATTING

    def test_no_retirement_once_target_is_reached(self):
        s = Sim(Rules(retire_at_runs=4, overs_per_innings=1))
        s.overs(1)  # A all dots: target 1
        s.four()
        assert s.state.finished
        assert s.innings(2).batters["b1"].status is BatterStatus.BATTING


class TestLastBatter:
    def test_all_out_when_one_short_by_default(self):
        s = Sim(players=3)
        s.out()
        s.out()
        assert s.innings(1).complete
        assert s.innings(1).wickets == 2

    def test_last_batter_bats_alone(self):
        s = Sim(Rules(last_batter_bats_alone=True), players=3)
        s.out()  # a1
        s.out()  # a3
        nb = next_ball(s.state)
        assert nb.alone
        assert nb.striker == "a2"
        s.ball(1)
        assert s.inn.striker == "a2"  # no partner to swap with
        s.dots(3)  # end of over: still facing
        assert s.inn.striker == "a2"
        s.rejects(E.CREASE_MISMATCH, non_striker="a1")
        s.out()
        assert s.innings(1).complete
        assert s.innings(1).wickets == 3

    def test_lone_batter_must_be_the_one_facing(self):
        s = Sim(Rules(last_batter_bats_alone=True), players=3)
        s.out()
        s.out()
        s.rejects(E.CREASE_MISMATCH, striker="a1", non_striker=None)

    def test_last_batter_alone_when_partner_is_the_last_one_in(self):
        """The final wicket leaves nobody at the crease but one batter yet to come."""
        s = Sim(Rules(last_batter_bats_alone=True), players=3)
        s.out()  # a1
        s.run_out(player="a2", runs=0, end=End.NON_STRIKER, new="a3")
        # a3 (striker) remains with nobody left: bats alone.
        assert next_ball(s.state).alone

    def test_new_lone_batter_walks_in(self):
        s = Sim(Rules(last_batter_bats_alone=True, retired_may_return=False), players=3)
        s.ball(0)
        s.retire(W.RETIRED_HURT, "a1")  # a1 gone for good
        s.ball(0)  # a3 in at the striker's end with a2
        s.out(player="a3")
        nb = next_ball(s.state)
        assert nb.alone
        assert nb.striker == "a2"

    def test_alone_mode_with_a_vacant_striker_end(self):
        """Both batters leave on one ball and exactly one batter is left to come in."""
        s = Sim(Rules(last_batter_bats_alone=True, retire_at_runs=1), players=3)
        s.run_out(1, player="a2", end=End.STRIKER)
        # a1 reached 1 and retires by rule; a2 is run out; only a3 is left (fresh).
        nb = next_ball(s.state)
        assert nb.alone
        assert nb.striker is None
        s.rejects(E.BATTER_NOT_AVAILABLE, striker="a2", non_striker=None)
        s.ball(0, striker="a3", non_striker=None)
        assert s.inn.striker == "a3"


def _with_wicket(ev, wicket):
    from dataclasses import replace

    return replace(ev, wicket=wicket)
