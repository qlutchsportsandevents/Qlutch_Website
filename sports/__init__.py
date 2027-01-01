"""Scoring for every sport but cricket: pure Python, no Django, no clock.

A match is its rules plus a list of events, and everything shown is worked out from those:

    state = replay("badminton", rules, events)

The phone app has the same engines in TypeScript (`mobile/src/engine/`), so it can score with
no signal. `sports/tests/vectors.json` holds matches both must agree on, to the last key.
Events and states are plain dicts because they travel as JSON.
"""

from .base import SportError
from .engine import SPORTS, clean_event, clean_rules, default_rules, replay

__all__ = ["SPORTS", "SportError", "clean_event", "clean_rules", "default_rules", "replay"]
