"""What the engines share."""

from __future__ import annotations

import re

SIDES = ("a", "b")


class SportError(ValueError):
    """An event the rules don't allow, or that makes no sense."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def other(side: str) -> str:
    return "b" if side == "a" else "a"


def whole(value, low: int, high: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


#: Never part of a name: control characters, half an emoji (which can't be stored), and marks
#: that turn the text around them back to front.
_JUNK = re.compile("[\x00-\x1f\x7f-\x9f\ud800-\udfff\u202a-\u202e\u2066-\u2069]")


def clean_name(value, limit: int) -> str:
    """A name as it's kept, or "" if there isn't one."""
    return _JUNK.sub("", value).strip()[:limit].rstrip() if isinstance(value, str) else ""


def finish(state: dict, winner: str | None, how: str) -> None:
    state["phase"] = "done"
    state["winner"] = winner
    state["how"] = how


def called_off(state: dict, event: dict) -> bool:
    """The endings any sport can have. True if `event` was one of them."""
    kind = event["kind"]
    if kind == "abandon":
        finish(state, None, "abandoned")
    elif kind == "walkover":
        # Only before a ball is hit; after that, giving up is retiring.
        if state["phase"] != "ready":
            raise SportError("already_started", "The match has started: retire them instead.")
        finish(state, other(event["side"]), "walkover")
    elif kind == "retire":
        if state["phase"] == "ready":
            raise SportError("not_started", "The match hasn't started: give a walkover instead.")
        finish(state, other(event["side"]), "retired")
    else:
        return False
    return True
