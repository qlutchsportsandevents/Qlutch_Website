"""Strike rotation, ends of overs, maidens, and the bowler laws (17.4, 17.8, quotas)."""

import pytest

from scoring import Rules, next_ball
from scoring import errors as E

from .helpers import Sim


class TestStrike:
    @pytest.mark.parametrize(("runs", "striker"), [(0, "a1"), (1, "a2"), (2, "a1"), (3, "a2")])
    def test_odd_runs_rotate_strike(self, runs, striker):
        s = Sim()
        s.ball(runs)
        assert s.inn.striker == striker

    def test_boundary_does_not_rotate(self):
        s = Sim()
        s.four()
        assert s.inn.striker == "a1"

    def test_end_of_over_swaps_ends(self):
        s = Sim()
        s.dots(6)
        assert s.inn.striker == "a2"
        assert s.inn.non_striker == "a1"

    def test_single_off_the_last_ball_keeps_strike(self):
        s = Sim()
        s.dots(5)
        s.ball(1)
        assert s.inn.striker == "a1"

    def test_scorer_can_correct_strike(self):
        """The event names who faced; a manual swap is accepted (pair must still match)."""
        s = Sim()
        s.ball(0, striker="a2", non_striker="a1")
        assert s.inn.batters["a2"].balls == 1

    def test_striker_must_be_at_the_crease(self):
        s = Sim()
        s.ball(0)
        s.rejects(E.CREASE_MISMATCH, striker="a3", non_striker="a1")

    def test_same_batter_at_both_ends_refused(self):
        s = Sim()
        s.rejects(E.SAME_BATTER, striker="a1", non_striker="a1")

    def test_non_striker_required(self):
        s = Sim()
        s.ball(0)
        s.rejects(E.CREASE_MISMATCH, non_striker=None)

    def test_batter_from_other_team_refused(self):
        s = Sim()
        s.rejects(E.NOT_IN_BATTING_XI, striker="b1", non_striker="a1")


class TestOvers:
    def test_over_summary_and_marks(self):
        s = Sim()
        s.balls(1, 0, 4)
        s.wide()
        s.balls(6, 0, 2)
        over = s.inn.overs[0]
        assert over.marks == ["1", "0", "4", "1wd", "6", "0", "2"]
        assert over.runs == 14
        assert over.legal_balls == 6
        assert over.bowlers == ["b1"]
        assert s.inn.deliveries[3].ball == 3  # a wide does not advance the ball count

    def test_maiden(self):
        s = Sim()
        s.dots(6)
        assert s.inn.bowlers["b1"].maidens == 1

    def test_byes_still_a_maiden_but_a_wide_is_not(self):
        s = Sim()
        s.dots(5)
        s.bye(1)
        assert s.inn.bowlers["b1"].maidens == 1
        s.dots(5)
        s.wide()
        s.ball(0)
        assert s.inn.bowlers["b2"].maidens == 0

    def test_new_over_needs_a_new_bowler(self):
        s = Sim()
        s.dots(6)
        nb = next_ball(s.state)
        assert nb.new_over
        assert "b1" not in nb.eligible_bowlers
        s.rejects(E.BOWLER_CONSECUTIVE, bowler="b1")

    def test_consecutive_overs_allowed_by_rule(self):
        s = Sim(Rules(allow_consecutive_overs=True))
        s.dots(6)
        s.ball(0, bowler="b1")
        assert s.inn.bowlers["b1"].legal_balls == 7


class TestBowlerChanges:
    def test_bowler_cannot_change_mid_over(self):
        s = Sim()
        s.ball(0)
        s.rejects(E.BOWLER_MID_OVER, bowler="b2")

    def test_bowler_locked_in_after_a_wide_first_ball(self):
        s = Sim()
        s.wide()
        s.rejects(E.BOWLER_MID_OVER, bowler="b2")

    def test_replacement_bowler_finishes_the_over(self):
        s = Sim()
        s.dots(3)
        s.ball(1, bowler="b2", bowler_replaced=True)
        s.dots(2)
        assert s.inn.overs[0].bowlers == ["b1", "b2"]
        assert s.inn.bowlers["b1"].legal_balls == 3
        assert s.inn.bowlers["b2"].legal_balls == 3
        assert s.inn.bowlers["b1"].maidens == 0  # shared over: no maiden
        # Neither may bowl the next over (Law 17.8).
        s.rejects(E.BOWLER_CONSECUTIVE, bowler="b1")
        s.rejects(E.BOWLER_CONSECUTIVE, bowler="b2")

    def test_replacement_cannot_be_who_bowled_the_previous_over(self):
        s = Sim()
        s.dots(6)  # b1
        s.ball(0)  # b2
        s.rejects(E.BOWLER_CONSECUTIVE, bowler="b1", bowler_replaced=True)

    def test_bowler_must_be_in_fielding_xi(self):
        s = Sim()
        s.rejects(E.NOT_IN_BOWLING_XI, bowler="a5")

    def test_over_quota(self):
        s = Sim(Rules(max_overs_per_bowler=1))
        s.dots(6, bowler="b1")
        s.dots(6, bowler="b2")
        s.rejects(E.BOWLER_QUOTA, bowler="b1")
        assert "b1" not in next_ball(s.state).eligible_bowlers

    def test_quota_counts_a_partial_over(self):
        s = Sim(Rules(max_overs_per_bowler=1))
        s.dots(3)
        s.dots(3, bowler="b2", bowler_replaced=True)
        s.dots(6, bowler="b3")
        s.rejects(E.BOWLER_QUOTA, bowler="b1")

    def test_next_ball_mid_over_offers_only_the_current_bowler(self):
        s = Sim()
        s.ball(0)
        nb = next_ball(s.state)
        assert nb.eligible_bowlers == ("b1",)
        assert not nb.new_over


class TestBowlerDeadlocks:
    """Found by Hypothesis: tiny XIs can leave nobody legally able to bowl."""

    def test_quota_is_relaxed_when_everyone_has_used_it(self):
        s = Sim(Rules(max_overs_per_bowler=1, overs_per_innings=3), players=2)
        s.dots(6, bowler="b1")
        s.dots(6, bowler="b2")
        assert next_ball(s.state).eligible_bowlers == ("b1",)
        s.ball(0, bowler="b1")

    def test_consecutive_rule_is_relaxed_when_both_bowlers_shared_the_last_over(self):
        s = Sim(players=2)
        s.dots(3, bowler="b1")
        s.dots(3, bowler="b2", bowler_replaced=True)
        assert next_ball(s.state).eligible_bowlers == ("b1", "b2")
        s.ball(0, bowler="b2")

    def test_mid_over_replacement_may_be_the_barred_bowler_if_nobody_else(self):
        s = Sim(players=2)
        s.dots(6, bowler="b1")
        s.ball(0, bowler="b2")
        s.ball(0, bowler="b1", bowler_replaced=True)
        assert s.inn.overs[1].bowlers == ["b2", "b1"]
