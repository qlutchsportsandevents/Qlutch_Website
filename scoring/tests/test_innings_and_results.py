"""Innings ends, chases, results, ties (super over / shared / bowl-out), penalties."""

from decimal import Decimal

import pytest

from scoring import (
    BallEvent,
    DecidedBy,
    EventKind,
    InningsEnd,
    PenaltyTo,
    ResultKind,
    Rules,
    TieHandling,
    match_result,
    next_ball,
    result_text,
)
from scoring import errors as E
from scoring.result import MatchResult
from scoring.scorecard import required_run_rate

from .helpers import Sim

ONE_OVER = Rules(overs_per_innings=1)


def tie_after_regulation(rules: Rules, runs: int = 6) -> Sim:
    s = Sim(rules)
    s.ball(runs)
    s.dots(5)
    s.ball(runs)
    s.dots(5)
    return s


class TestInningsEnd:
    def test_overs_complete_starts_second_innings_with_target(self):
        s = Sim(ONE_OVER)
        s.balls(1, 2, 0, 4, 0, 1)
        first = s.innings(1)
        assert first.complete
        assert first.end_reason is InningsEnd.OVERS_COMPLETE
        second = s.inn
        assert (second.number, second.batting_team, second.target) == (2, "B", 9)
        nb = next_ball(s.state)
        assert nb.available_batters[:2] == ("b1", "b2")
        assert nb.new_over
        assert nb.eligible_bowlers[0] == "a1"  # bowling side changed; nobody barred

    def test_all_out(self):
        s = Sim(players=3)
        s.out()
        s.out()
        assert s.innings(1).end_reason is InningsEnd.ALL_OUT
        assert s.innings(1).legal_balls == 2
        assert s.inn.number == 2

    def test_chase_ends_mid_over_when_target_reached(self):
        s = Sim(ONE_OVER)
        s.ball(4)
        s.dots(5)
        s.ball(1)
        s.ball(4)
        assert s.state.finished
        assert s.inn.end_reason is InningsEnd.TARGET_REACHED
        result = match_result(s.state)
        assert result == MatchResult(ResultKind.WIN, "B", by_wickets=6, balls_remaining=4)
        assert result_text(result) == "B won by 6 wickets (4 balls left)"

    def test_chase_won_on_a_wide(self):
        s = Sim(ONE_OVER)
        s.ball(1)
        s.dots(5)
        s.ball(1)
        s.wide()
        assert s.state.finished
        assert match_result(s.state).winner == "B"

    def test_target_reached_on_a_run_out_still_wins(self):
        s = Sim(ONE_OVER)
        s.ball(1)
        s.dots(5)
        s.ball(1)
        s.run_out(1, player="b2")
        assert s.inn.end_reason is InningsEnd.TARGET_REACHED
        assert match_result(s.state).by_wickets == 5

    def test_defending_side_wins_by_runs(self):
        s = Sim(ONE_OVER)
        s.ball(6)
        s.dots(5)
        s.ball(1)
        s.dots(5)
        result = match_result(s.state)
        assert (result.winner, result.by_runs) == ("A", 5)
        assert result_text(result) == "A won by 5 runs"

    def test_win_on_the_last_ball_has_no_balls_left_text(self):
        s = Sim(ONE_OVER)
        s.ball(1)
        s.dots(5)
        s.dots(5)
        s.ball(2)
        assert result_text(match_result(s.state)) == "B won by 6 wickets"

    def test_win_by_one_run_and_one_wicket_are_singular(self):
        assert result_text(MatchResult(ResultKind.WIN, "A", by_runs=1)) == "A won by 1 run"
        text = result_text(MatchResult(ResultKind.WIN, "A", by_wickets=1, balls_remaining=1))
        assert text == "A won by 1 wicket (1 ball left)"

    def test_chasing_all_out_short_of_target(self):
        s = Sim(ONE_OVER, players=2)
        s.ball(2)
        s.dots(5)
        s.out()
        assert match_result(s.state).by_runs == 2

    def test_wickets_in_hand_with_last_batter_alone_rule(self):
        s = Sim(Rules(overs_per_innings=1, last_batter_bats_alone=True), players=3)
        s.ball(1)
        s.dots(5)
        s.ball(2)
        assert match_result(s.state).by_wickets == 3

    def test_no_events_after_the_match(self):
        s = Sim(ONE_OVER)
        s.ball(4)
        s.dots(5)
        s.four()
        s.ball(1)
        assert s.state.finished
        assert next_ball(s.state) is None
        s.rejects(E.MATCH_COMPLETE, ev=BallEvent(striker="b1", non_striker="b2", bowler="a1"))

    def test_in_progress_and_abandoned(self):
        s = Sim(ONE_OVER)
        s.ball(1)
        assert match_result(s.state).kind is ResultKind.IN_PROGRESS
        assert match_result(s.state, abandoned=True).kind is ResultKind.NO_RESULT
        assert result_text(match_result(s.state)) == "In progress"
        assert result_text(match_result(s.state, abandoned=True)) == "No result"

    def test_abandoned_after_a_result_keeps_the_result(self):
        s = Sim(ONE_OVER)
        s.ball(1)
        s.dots(5)
        s.dots(6)
        assert match_result(s.state, abandoned=True).winner == "A"

    def test_required_run_rate(self):
        s = Sim(ONE_OVER)
        s.ball(6)
        s.dots(5)
        assert required_run_rate(s.innings(1)) is None
        s.dots(3)
        assert required_run_rate(s.inn) == Decimal("14.00")
        assert next_ball(s.state).runs_needed == 7


class TestTies:
    def test_super_over_after_a_tie(self):
        s = tie_after_regulation(Rules(overs_per_innings=1))
        assert not s.state.finished
        so = s.inn
        assert so.is_super_over
        assert (so.number, so.batting_team, so.max_legal_balls, so.max_wickets) == (3, "B", 6, 2)
        assert match_result(s.state).kind is ResultKind.IN_PROGRESS

    def test_super_over_is_all_out_at_two_wickets(self):
        s = tie_after_regulation(Rules(overs_per_innings=1))
        s.four()
        s.out()
        s.out()
        assert s.innings(3).end_reason is InningsEnd.ALL_OUT
        assert s.inn.target == 5
        assert s.inn.batting_team == "A"

    def test_super_over_winner(self):
        s = tie_after_regulation(Rules(overs_per_innings=1))
        s.six()
        s.dots(5)
        s.ball(1)
        s.dots(5)
        result = match_result(s.state)
        assert (result.winner, result.decided_by) == ("B", DecidedBy.SUPER_OVER)
        assert result_text(result) == "B won the super over"
        assert s.state.finished

    def test_super_over_chase_in_progress(self):
        s = tie_after_regulation(Rules(overs_per_innings=1))
        s.ball(4)
        s.dots(5)
        s.ball(1)
        assert s.inn.number == 4
        assert match_result(s.state).kind is ResultKind.IN_PROGRESS
        assert match_result(s.state, abandoned=True).kind is ResultKind.TIE

    def test_super_over_chased_down(self):
        s = tie_after_regulation(Rules(overs_per_innings=1))
        s.ball(1)
        s.dots(5)
        s.ball(2)
        assert match_result(s.state).winner == "A"

    def test_tied_super_over_goes_to_another(self):
        s = tie_after_regulation(Rules(overs_per_innings=1))
        s.ball(2)
        s.dots(5)
        s.ball(2)
        s.dots(5)
        assert s.inn.number == 5
        assert s.inn.is_super_over
        assert s.inn.batting_team == "A"  # side that batted second in the last super over
        assert match_result(s.state).kind is ResultKind.IN_PROGRESS
        assert match_result(s.state, abandoned=True).kind is ResultKind.TIE

    def test_super_over_ignores_bowler_quota(self):
        s = tie_after_regulation(Rules(overs_per_innings=1, max_overs_per_bowler=1))
        assert "a1" in next_ball(s.state).eligible_bowlers

    def test_shared_tie(self):
        s = tie_after_regulation(Rules(overs_per_innings=1, tie_handling=TieHandling.SHARED))
        assert s.state.finished
        result = match_result(s.state)
        assert result.kind is ResultKind.TIE
        assert result_text(result) == "Match tied"

    def test_bowl_out(self):
        s = tie_after_regulation(Rules(overs_per_innings=1, tie_handling=TieHandling.BOWL_OUT))
        assert s.state.finished
        waiting = match_result(s.state)
        assert waiting.kind is ResultKind.AWAITING_BOWL_OUT
        assert result_text(waiting) == "Match tied; a bowl-out will decide it"
        won = match_result(s.state, bowl_out_winner="A")
        assert (won.winner, won.decided_by) == ("A", DecidedBy.BOWL_OUT)
        assert result_text(won) == "A won the bowl-out"
        assert match_result(s.state, abandoned=True).kind is ResultKind.TIE
        with pytest.raises(ValueError, match="bowl_out_winner"):
            match_result(s.state, bowl_out_winner="Z")


class TestPenalties:
    def test_penalty_to_batting_side(self):
        s = Sim()
        s.penalty(5)
        assert s.inn.runs == 5
        assert s.inn.extras.penalties == 5
        assert s.inn.legal_balls == 0

    def test_penalty_to_fielding_side_before_they_bat_is_carried(self):
        s = Sim(ONE_OVER)
        s.ball(1)
        s.penalty(5, PenaltyTo.FIELDING)
        assert s.inn.runs == 1
        s.dots(5)
        assert s.inn.runs == 5  # B starts its innings on 5
        assert s.inn.extras.penalties == 5
        assert s.inn.target == 2

    def test_carried_penalty_that_beats_the_target_ends_the_match_at_once(self):
        """Found by Hypothesis: A bowled out for 0 after conceding 5 penalty runs."""
        s = Sim(ONE_OVER, players=2)
        s.penalty(5, PenaltyTo.FIELDING)
        s.out()
        assert s.state.finished
        assert s.inn.end_reason is InningsEnd.TARGET_REACHED
        assert s.inn.legal_balls == 0
        assert match_result(s.state).winner == "B"

    def test_penalty_to_fielding_side_after_they_batted_raises_the_target(self):
        s = Sim(ONE_OVER)
        s.ball(4)
        s.dots(5)
        s.penalty(5, PenaltyTo.FIELDING)
        assert s.innings(1).runs == 9
        assert s.inn.target == 10

    def test_penalty_can_win_the_match(self):
        s = Sim(ONE_OVER)
        s.ball(4)
        s.dots(5)
        s.four()
        s.penalty(5)
        assert s.state.finished
        assert match_result(s.state).winner == "B"

    def test_penalty_must_be_positive(self):
        s = Sim()
        s.rejects(E.INVALID_PENALTY, ev=BallEvent(kind=EventKind.PENALTY, penalty_runs=0))
