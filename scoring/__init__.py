"""Qlutch cricket scoring engine. Pure Python: no Django imports allowed in this package.

Typical use:

    from scoring import MatchSetup, TeamSheet, Rules, BallEvent, replay, apply

    state = replay(setup, stored_events)        # lenient read
    state = apply(state, new_event)             # strict write; raises ScoringError
"""

from .engine import Mode, NextBall, apply, available_batters, new_match, next_ball, replay, validate
from .errors import Issue, ScoringError
from .events import BallEvent, End, EventKind, MatchSetup, PenaltyTo, TeamSheet, Wicket
from .result import DecidedBy, MatchResult, ResultKind, match_result, result_text
from .rules import BallType, Extra, Rules, TieHandling, WicketType
from .state import InningsEnd, InningsState, MatchState

__all__ = [
    "BallEvent",
    "BallType",
    "DecidedBy",
    "End",
    "EventKind",
    "Extra",
    "InningsEnd",
    "InningsState",
    "Issue",
    "MatchResult",
    "MatchSetup",
    "MatchState",
    "Mode",
    "NextBall",
    "PenaltyTo",
    "ResultKind",
    "Rules",
    "ScoringError",
    "TeamSheet",
    "TieHandling",
    "Wicket",
    "WicketType",
    "apply",
    "available_batters",
    "match_result",
    "new_match",
    "next_ball",
    "replay",
    "result_text",
    "validate",
]
