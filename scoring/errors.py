"""Scoring errors carry a stable code (for the API/UI) and a message written for a scorer."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Issue:
    code: str
    message: str
    #: A fatal issue means the event cannot be applied at all, even in replay mode.
    fatal: bool = False


class ScoringError(ValueError):
    def __init__(self, issue: Issue):
        super().__init__(issue.message)
        self.code = issue.code
        self.message = issue.message


# Stable error codes. The UI maps these to help text; never rename one.
MATCH_COMPLETE = "match_complete"
MISSING_PLAYER = "missing_player"
SAME_BATTER = "same_batter"
NOT_IN_BATTING_XI = "not_in_batting_xi"
NOT_IN_BOWLING_XI = "not_in_bowling_xi"
CREASE_MISMATCH = "crease_mismatch"
BATTER_NOT_AVAILABLE = "batter_not_available"
BOWLER_MID_OVER = "bowler_mid_over"
BOWLER_CONSECUTIVE = "bowler_consecutive_overs"
BOWLER_QUOTA = "bowler_quota"
INVALID_RUNS = "invalid_runs"
INVALID_BOUNDARY = "invalid_boundary"
INVALID_EXTRA = "invalid_extra"
WICKET_NOT_ALLOWED = "wicket_not_allowed"
WICKET_WRONG_BATTER = "wicket_wrong_batter"
WICKET_WITH_RUNS = "wicket_with_runs"
FIELDER_REQUIRED = "fielder_required"
FIELDER_NOT_IN_XI = "fielder_not_in_xi"
INVALID_PENALTY = "invalid_penalty"
INVALID_RETIREMENT = "invalid_retirement"
INVALID_TIMED_OUT = "invalid_timed_out"
