"""The way in: rules and events are checked here, then handed to the sport's engine."""

from __future__ import annotations

from . import football, rally
from .base import SIDES, SportError, called_off, clean_name, whole

_RALLY = {"cap": None, "last_points": None, "side_out": False, "doubles": False, "win_by": 2}

#: How each sport is played unless the match says otherwise.
SPORTS: dict[str, dict] = {
    "badminton": _RALLY | {"best_of": 3, "points": 21, "cap": 30},
    "pickleball": _RALLY | {"best_of": 3, "points": 11, "side_out": True, "doubles": True},
    "volleyball": _RALLY | {"best_of": 3, "points": 25, "last_points": 15, "doubles": True},
    "football": {
        "periods": 2,
        "minutes": 45,
        #: Each half of extra time. 0: straight to penalties.
        "extra_minutes": 0,
        "needs_winner": False,
        "kicks": 5,
    },
}

_LIMITS = {
    "points": (1, 99),
    "win_by": (1, 2),
    "minutes": (1, 90),
    "extra_minutes": (0, 30),
    "kicks": (1, 10),
}
_CHOICES = {"best_of": (1, 3, 5, 7), "periods": (1, 2, 4)}
_OPTIONAL = {"cap": (1, 199), "last_points": (1, 99)}

_KINDS = {
    "rally": ("serve", "rally", "retire", "walkover", "abandon"),
    "football": ("start", "end", "goal", "card", "kick", "retire", "walkover", "abandon"),
}
_SIDELESS = ("start", "end", "abandon")
#: No real clock is outside this: milliseconds from 1970 to about 2100.
_LATEST = 4_102_444_800_000


def _engine(sport: str):
    if sport not in SPORTS:
        raise SportError("bad_sport", "Qlutch can't score that sport yet.")
    return football if sport == "football" else rally


def default_rules(sport: str) -> dict:
    _engine(sport)
    return dict(SPORTS[sport])


def clean_rules(sport: str, rules: dict | None) -> dict:
    """The sport's rules with `rules` on top, or SportError if they can't be played."""
    full = default_rules(sport)
    for key, value in (rules or {}).items():
        if key not in full:
            raise SportError("bad_rules", f"Unknown rule: {str(key)[:40]}.")
        if key in _CHOICES:
            ok = whole(value, 0, 99) and value in _CHOICES[key]
        elif key in _OPTIONAL:
            ok = value is None or whole(value, *_OPTIONAL[key])
        elif key in _LIMITS:
            ok = whole(value, *_LIMITS[key])
        else:
            ok = isinstance(value, bool)
        if not ok:
            raise SportError("bad_rules", f"That isn't a value for {key}.")
        full[key] = value
    if full.get("cap") and full["cap"] < full["points"]:
        raise SportError("bad_rules", "The cap can't be below the points to win.")
    return full


def clean_event(sport: str, event) -> dict:
    """Only the keys the engines know, each of the right type. Anything else is refused."""
    kinds = _KINDS["football" if _engine(sport) is football else "rally"]
    if not isinstance(event, dict) or event.get("kind") not in kinds:
        raise SportError("bad_event", "That can't happen in this sport.")
    kind = event["kind"]
    clean: dict = {"kind": kind}
    if kind not in _SIDELESS:
        if event.get("side") not in SIDES:
            raise SportError("bad_event", "Which side?")
        clean["side"] = event["side"]
    if kind == "goal":
        clean["own"] = event.get("own") is True
        clean["penalty"] = event.get("penalty") is True
    if kind == "card":
        if event.get("card") not in ("yellow", "red"):
            raise SportError("bad_event", "Yellow or red?")
        clean["card"] = event["card"]
    if kind == "kick":
        if not isinstance(event.get("scored"), bool):
            raise SportError("bad_event", "Scored or missed?")
        clean["scored"] = event["scored"]
    if kind in ("goal", "card"):
        name, player = event.get("name"), event.get("player")
        clean["name"] = clean_name(name, 40)
        clean["player"] = player if whole(player, 1, 2**62) else None
    if not whole(event.get("at"), 0, _LATEST):
        raise SportError("bad_event", "When did it happen?")
    clean["at"] = event["at"]
    return clean


def replay(sport: str, rules: dict | None, events: list[dict]) -> dict:
    """The match after `events`. Raises SportError at the first one the rules don't allow."""
    engine = _engine(sport)
    full = clean_rules(sport, rules)
    state = engine.new_state(full)
    for event in events:
        if state["phase"] == "done":
            raise SportError("match_over", "The match is over. Undo first to change it.")
        clean = clean_event(sport, event)
        if not called_off(state, clean):
            engine.apply(full, sport, state, clean)
    return engine.tidy(state)
