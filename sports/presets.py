"""The usual ways each sport is played, to set up a tournament or a match in one choice.

The app has the same list in `mobile/src/lib/presets.ts`; its tests compare the two.
"""

from __future__ import annotations

from .engine import SPORTS, clean_rules

PRESETS: dict[str, list[tuple[str, dict]]] = {
    "badminton": [
        ("Best of 3 to 21", {"best_of": 3, "points": 21, "cap": 30}),
        ("One game to 21", {"best_of": 1, "points": 21, "cap": 30}),
        ("Best of 3 to 15", {"best_of": 3, "points": 15, "cap": 21}),
        ("One game to 15", {"best_of": 1, "points": 15, "cap": 21}),
        ("Best of 3 to 11", {"best_of": 3, "points": 11, "cap": 15}),
    ],
    "pickleball": [
        ("Best of 3 to 11", {"best_of": 3, "points": 11}),
        ("One game to 11", {"best_of": 1, "points": 11}),
        ("One game to 15", {"best_of": 1, "points": 15}),
        ("One game to 21", {"best_of": 1, "points": 21}),
    ],
    "volleyball": [
        ("Best of 3 to 25", {"best_of": 3, "points": 25, "last_points": 15}),
        ("Best of 5 to 25", {"best_of": 5, "points": 25, "last_points": 15}),
        ("Best of 3 to 15", {"best_of": 3, "points": 15, "last_points": None}),
        ("One set to 25", {"best_of": 1, "points": 25, "last_points": None}),
    ],
    "football": [
        ("2 \u00d7 45 min", {"periods": 2, "minutes": 45}),
        ("2 \u00d7 30 min", {"periods": 2, "minutes": 30}),
        ("2 \u00d7 20 min", {"periods": 2, "minutes": 20}),
        ("2 \u00d7 15 min", {"periods": 2, "minutes": 15}),
        ("2 \u00d7 10 min", {"periods": 2, "minutes": 10}),
        ("4 \u00d7 10 min", {"periods": 4, "minutes": 10}),
    ],
}


def preset_of(sport: str, rules: dict | None) -> int | None:
    """Which preset these rules are, if one of them."""
    full = clean_rules(sport, rules)
    for i, (_, preset) in enumerate(PRESETS[sport]):
        if all(full[k] == v for k, v in preset.items()):
            return i
    return None


def differences(sport: str, rules: dict) -> dict:
    """Only what isn't the sport's own way of playing."""
    return {k: v for k, v in clean_rules(sport, rules).items() if v != SPORTS[sport][k]}


def in_words(sport: str, rules: dict | None) -> str:
    """ "Best of 3 to 21, doubles": what a tournament plays."""
    full = clean_rules(sport, rules)
    i = preset_of(sport, rules)
    if i is not None:
        text = PRESETS[sport][i][0]
    elif sport == "football":
        text = f"{full['periods']} \u00d7 {full['minutes']} min"
    else:
        text = f"Best of {full['best_of']} to {full['points']}"
    if sport in ("badminton", "pickleball"):
        text += ", doubles" if full["doubles"] else ", singles"
    return text
