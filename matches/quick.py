"""Quick matches: made on a phone in a few taps, by anyone, outside any tournament.

They are private in the sense that matters: nothing lists them, search engines are told to
keep out, and the only way to one is its link (`/x/<code>/`).
"""

from __future__ import annotations

import secrets
import uuid
from typing import Any

from django.db import IntegrityError, transaction

import sports
from accounts.models import PlayerProfile
from core.models import Sport, audit
from core.names import MESSAGE, is_rude
from scoring.rules import BallType, TieHandling
from sports.base import clean_name, whole
from teams.models import Team

from . import services
from .models import Match, MatchSquad

MAX_PLAYERS = 15
MAX_OVERS = 50


def _bad(message: str) -> services.MatchServiceError:
    return services.MatchServiceError("bad_request", message)


def _name(value, limit: int, what: str) -> str:
    name = clean_name(" ".join(value.split()) if isinstance(value, str) else "", limit)
    if not name:
        raise _bad(f"{what} needs a name.")
    if is_rude(name):
        raise _bad(f"{MESSAGE} ({name})")
    return name


def _side(data: Any, which: str, cricket: bool) -> tuple[str, list[str]]:
    if not isinstance(data, dict):
        raise _bad(f"Side {which} is missing.")
    players = data.get("players") or []
    if not isinstance(players, list) or len(players) > MAX_PLAYERS:
        raise _bad(f"A side can have up to {MAX_PLAYERS} players.")
    if cricket and len(players) < 2:
        raise _bad("Each side needs at least two players.")
    return _name(data.get("name"), 60, f"Side {which}"), [_name(p, 60, "A player") for p in players]


#: Rules a phone may change, and what they can be.
_NUMBERS = {
    "overs_per_innings": (1, MAX_OVERS),
    "balls_per_over": (4, 8),
    "wide_runs": (0, 5),
    "no_ball_runs": (0, 5),
}
_OPTIONAL = {"max_overs_per_bowler": (1, MAX_OVERS), "retire_at_runs": (1, 500)}
_SWITCHES = (
    "allow_consecutive_overs",
    "wide_rebowl",
    "no_ball_rebowl",
    "free_hit",
    "last_batter_bats_alone",
    "retired_may_return",
)
_CHOICES = {"tie_handling": tuple(TieHandling), "ball_type": tuple(BallType)}


def _cricket_rules(rules: dict, size: int) -> dict:
    """The changes to the usual rules, checked. The size of a side is however many came."""
    chosen: dict[str, Any] = {}
    for key, value in rules.items():
        if key in _SWITCHES:
            ok = isinstance(value, bool)
        elif key in _CHOICES:
            ok = isinstance(value, str) and value in _CHOICES[key]
        elif key in _OPTIONAL:
            ok = value is None or whole(value, *_OPTIONAL[key])
        elif key in _NUMBERS:
            ok = whole(value, *_NUMBERS[key])
        else:
            continue  # sent by a newer app, or fixed by the size of the sides
        if not ok:
            raise _bad(f"That isn't a value for {key}.")
        chosen[key] = value
    return chosen | {"players_per_side": size}


def create_quick_match(user, data: dict[str, Any]) -> tuple[Match, bool]:
    """The match in `data`, and whether it was made now. Safe to resend: the same
    `client_id` from the same person gives the same match back."""
    try:
        client_id = uuid.UUID(str(data.get("client_id", "")))
    except ValueError as exc:
        raise _bad("The match has no id.") from exc
    if existing := _made_before(user, client_id):
        return existing, False
    try:
        return _create(user, client_id, data), True
    except IntegrityError:
        # Sent twice at once, and the other one got there first.
        if existing := _made_before(user, client_id):
            return existing, False
        raise


def _made_before(user, client_id: uuid.UUID) -> Match | None:
    match = Match.objects.filter(client_id=client_id).first()
    if match is not None and match.created_by_id != user.pk:
        raise _bad("That match belongs to someone else.")
    return match


@transaction.atomic
def _create(user, client_id: uuid.UUID, data: dict[str, Any]) -> Match:
    sport = data.get("sport")
    if sport not in Sport.values:
        raise _bad("Qlutch can't score that sport yet.")
    cricket = sport == Sport.CRICKET
    rules = data.get("rules") or {}
    if not isinstance(rules, dict):
        raise _bad("The rules couldn't be read.")
    sides = [_side(data.get(s), s.upper(), cricket) for s in ("a", "b")]
    if cricket:
        rules = _cricket_rules(rules, max(len(players) for _, players in sides))
        toss, decision = data.get("toss"), data.get("decision")
        if toss not in ("a", "b") or decision not in Match.TossDecision.values:
            raise _bad("Who won the toss, and what did they choose?")
    else:
        try:
            sports.clean_rules(sport, rules)
        except sports.SportError as exc:
            raise _bad(exc.message) from exc

    teams = [
        Team.objects.create(name=name, sport=sport, kind=Team.Kind.CASUAL, created_by=user)
        for name, _ in sides
    ]
    match = Match.objects.create(
        sport=sport,
        team_a=teams[0],
        team_b=teams[1],
        rules_override=rules,
        created_by=user,
        client_id=client_id,
        share_code=secrets.token_urlsafe(9),
    )
    if cricket:
        for team, (_, players) in zip(teams, sides, strict=True):
            rows = [
                MatchSquad(
                    match=match,
                    team=team,
                    player=PlayerProfile.objects.create(display_name=name, casual=True),
                    is_playing=True,
                    batting_order=order,
                )
                for order, name in enumerate(players, start=1)
            ]
            MatchSquad.objects.bulk_create(rows)
        winner = teams[0] if toss == "a" else teams[1]
        services.start_match(match, toss_winner_id=winner.pk, decision=decision, by=user)
        match.refresh_from_db()
    audit(user, "create_quick_match", match)
    return match


@transaction.atomic
def rename(match: Match, data: dict[str, Any], *, by) -> Match:
    """Correct the names in a quick match. Everyone keeps their place, so no score changes."""
    match = services.lock(match)
    if not match.is_quick:
        raise services.MatchServiceError("not_quick", "Only quick matches can be renamed here.")
    for which, team in (("a", match.team_a), ("b", match.team_b)):
        name, players = _side(data.get(which), which.upper(), match.is_cricket)
        rows = list(
            match.squad.filter(team=team, is_playing=True)
            .select_related("player")
            .order_by("batting_order", "id")
        )
        if match.is_cricket and len(rows) != len(players):
            raise _bad(f"Side {which.upper()} has {len(rows)} players.")
        team.name = name
        team.save(update_fields=["name", "updated_at"])
        for row, player in zip(rows, players, strict=False):
            row.player.display_name = player
        PlayerProfile.objects.bulk_update([row.player for row in rows], ["display_name"])
    audit(by, "rename_quick_match", match)
    services.recompute_match(match)  # the result names a side
    return match


@transaction.atomic
def delete_quick_match(match: Match, *, by) -> None:
    """Gone for good, with the teams and players made for it."""
    if not match.is_quick:
        raise services.MatchServiceError("not_quick", "Only quick matches can be deleted.")
    audit(by, "delete_quick_match", match)
    teams = [match.team_a_id, match.team_b_id]
    players = list(match.squad.values_list("player_id", flat=True))
    match.balls.all().delete()  # before the players they point to
    match.delete()
    Team.objects.filter(pk__in=teams, kind=Team.Kind.CASUAL).delete()
    PlayerProfile.objects.filter(pk__in=players, casual=True, user=None).delete()
