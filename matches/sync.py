"""Keeping a phone's copy of a match and the server's the same, for every sport.

The phone scores without a signal and sends what it has when it gets one. One request says:

    after   the id of the last event we both have (None: none)
    events  every event the phone has after that one, in order
    undo    ids the phone knew the server had, and has since undone

`sync` makes the server's log equal the phone's, but only by removing events the phone named
in `undo`. If the server has anything else after `after`, somebody else has been scoring: it
raises `Conflict` and changes nothing. So nobody's scoring is ever overwritten by surprise,
and a request can be sent any number of times.

A phone also numbers its requests. One that was stuck in the network and arrives after a
newer one is refused, or it could bring back a point the scorer has since undone.

In JSON a cricketer is a place in the batting order, "a1" to "b11", so a phone can score a
match before the server has given its players ids.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from django.db import transaction
from django.utils import timezone

import sports
from scoring import ScoringError, apply, replay
from tournaments.services import mark_live

from . import services, sport_io
from .engine_io import ball_snapshot, build_setup, event_fields, stored_events
from .models import Ball, BallEditLog, Match, MatchEvent
from .offline import BadEvent, event_from_json

SIDES = ("a", "b")


class SyncError(services.MatchServiceError):
    """`event`: the id of the event that was refused, if it was one."""

    def __init__(self, code: str, message: str, event: str | None = None):
        super().__init__(code, message)
        self.event = event


class Conflict(SyncError):
    def __init__(self):
        super().__init__("conflict", "Someone else has scored in this match.")


class Stale(SyncError):
    def __init__(self):
        super().__init__("stale", "A newer request from this phone got here first.")


@dataclass(frozen=True)
class Sender:
    """Which phone, and the number of this request: higher than any it sent before."""

    device: uuid.UUID
    number: int


#: Phones remembered per match. The oldest is forgotten first.
MAX_PHONES = 20


def _take_turn(match: Match, sender: Sender) -> None:
    device = str(sender.device)
    seen = dict(match.sync_seen)
    if sender.number <= seen.pop(device, 0):
        raise Stale
    match.sync_seen = dict([*seen.items(), (device, sender.number)][-MAX_PHONES:])
    Match.objects.filter(pk=match.pk).update(sync_seen=match.sync_seen)


@dataclass(frozen=True)
class Change:
    """What to do to the server's log: remove the last `drop` events, then add `new`."""

    drop: list[uuid.UUID]
    new: list[dict[str, Any]]
    start: int  # position of the first new event


def _uuid(value) -> uuid.UUID:
    try:
        return uuid.UUID(value if isinstance(value, str) else "")
    except ValueError as exc:
        raise SyncError("bad_request", "An event has no id.") from exc


def plan(
    server: list[uuid.UUID],
    after: uuid.UUID | None,
    events: list[dict[str, Any]],
    undo: set[uuid.UUID],
) -> Change:
    """Work out the change, or raise Conflict. Pure, so every case is easy to test."""
    if after is None:
        base = 0
    elif after in server:
        base = server.index(after) + 1
    else:
        raise Conflict  # the event we agreed on is gone: someone undid it
    ids = [e["id"] for e in events]
    if len(set(ids)) != len(ids):
        raise SyncError("bad_request", "An event is listed twice.")
    tail = server[base:]
    same = 0
    while same < min(len(tail), len(ids)) and tail[same] == ids[same]:
        same += 1
    drop = tail[same:]
    if any(e not in undo for e in drop):
        raise Conflict
    return Change(drop, events[same:], base + same)


# --- Cricketers as "a1" ----------------------------------------------------------------------


def player_refs(match: Match) -> dict[str, int]:
    """'a1' -> player id, for both playing sides in batting order."""
    refs: dict[str, int] = {}
    count = {match.team_a_id: 0, match.team_b_id: 0}
    for row in match.squad.filter(is_playing=True).order_by("batting_order", "id"):
        count[row.team_id] += 1
        refs[f"{'a' if row.team_id == match.team_a_id else 'b'}{count[row.team_id]}"] = (
            row.player_id
        )
    return refs


def _swap(data: dict[str, Any], table: dict) -> dict[str, Any]:
    """The same event with every player looked up in `table`."""

    def look(ref):
        if ref is None:
            return None
        if not isinstance(ref, (str, int)) or ref not in table:
            raise BadEvent("a player who isn't in this match")
        return table[ref]

    out = dict(data)
    for key in ("striker", "non_striker", "bowler"):
        out[key] = look(data.get(key))
    if wicket := data.get("wicket"):
        if not isinstance(wicket, dict):
            raise BadEvent("wicket must be an object")
        fielders = wicket.get("fielders") or []
        if not isinstance(fielders, list):
            raise BadEvent("fielders must be a list")
        out["wicket"] = wicket | {
            "player_out": look(wicket.get("player_out")),
            "fielders": [look(f) for f in fielders],
        }
    return out


def ball_json(ball: Ball, names: dict[int, str]) -> dict[str, Any]:
    """A stored ball as the phone writes it. `names`: player id -> 'a1'."""
    fielders = [f for f in (ball.fielder_id, ball.second_fielder_id) if f is not None]
    wicket = None
    if ball.wicket_type:
        wicket = {
            "kind": ball.wicket_type,
            "player_out": ball.player_out_id,
            "fielders": fielders,
            "end": ball.crease_end or None,
        }
    data = {
        "kind": ball.kind,
        "striker": ball.striker_id,
        "non_striker": ball.non_striker_id,
        "bowler": ball.bowler_id,
        "runs": ball.runs,
        "boundary": ball.is_boundary,
        "extra": ball.extra,
        "extra_runs": ball.extra_runs,
        "no_ball_extra": ball.no_ball_extra,
        "wicket": wicket,
        "penalty_runs": ball.penalty_runs,
        "penalty_to": ball.penalty_to,
        "bowler_replaced": ball.bowler_replaced,
    }
    return {"id": str(ball.pk)} | _swap(data, names)


def log_json(match: Match) -> list[dict[str, Any]]:
    """The whole log, as the phone keeps it."""
    if not match.is_cricket:
        return [{"id": str(e.pk)} | e.data for e in sport_io.live_events(match)]
    names = {player: ref for ref, player in player_refs(match).items()}
    return [ball_json(b, names) for b in match.balls.order_by("seq")]


# --- Applying a change -----------------------------------------------------------------------


def _undone_before(match: Match, ids: list[uuid.UUID]) -> bool:
    """One of these was undone here already: a late copy, never to be brought back."""
    if match.is_cricket:
        return BallEditLog.objects.filter(
            match=match, ball_id__in=ids, action=BallEditLog.Action.UNDO
        ).exists()
    return match.events.filter(pk__in=ids).exclude(undone_at=None).exists()


def _write_sport(match: Match, change: Change, by) -> None:
    now = timezone.now()
    match.events.filter(pk__in=change.drop).update(undone_at=now, undone_by=by)
    if match.rules_snapshot is None:
        match.rules_snapshot = sport_io.current_rules(match)
        if match.tournament_id and change.new:
            mark_live(match.tournament, by=by)
    kept = list(sport_io.live_events(match).values_list("data", flat=True))
    clean = []
    for event in change.new:
        try:
            clean.append(sports.clean_event(match.sport, event))
        except sports.SportError as exc:
            raise SyncError(exc.code, exc.message, str(event["id"])) from exc
    # Replaying from the start for each event would be slow for a long queue, so find the
    # one that's wrong only when something is.
    try:
        sport_io.replay(match, kept + clean)
    except sports.SportError:
        for n, event in enumerate(change.new, start=1):
            try:
                sport_io.replay(match, kept + clean[:n])
            except sports.SportError as exc:
                raise SyncError(exc.code, exc.message, str(event["id"])) from exc
    MatchEvent.objects.bulk_create(
        MatchEvent(id=event["id"], match=match, seq=change.start + i, data=data, scored_by=by)
        for i, (event, data) in enumerate(zip(change.new, clean, strict=True))
    )
    if not (kept or clean):
        match.rules_snapshot = None  # everything undone: not started again


def _write_cricket(match: Match, change: Change, by):
    if match.rules_snapshot is None:
        raise SyncError(services.NOT_STARTED, "Record the toss before scoring.")
    if change.drop:
        gone = list(match.balls.filter(pk__in=change.drop))
        BallEditLog.objects.bulk_create(
            BallEditLog(
                match=match,
                ball_id=ball.pk,
                seq=ball.seq,
                editor=by,
                action=BallEditLog.Action.UNDO,
                before=ball_snapshot(ball),
            )
            for ball in gone
        )
        match.balls.filter(pk__in=change.drop).delete()
        match.bowl_out_winner = None
    refs = player_refs(match)
    state = replay(build_setup(match), stored_events(match))
    rows = []
    for i, data in enumerate(change.new):
        try:
            event = event_from_json(_swap(data, refs), any_kind=True)
            state = apply(state, event)
            fields = event_fields(event)
        except ScoringError as exc:
            raise SyncError(exc.code, exc.message, str(data["id"])) from exc
        except ValueError as exc:
            raise SyncError(services.BAD_BALL, str(exc), str(data["id"])) from exc
        rows.append(Ball(id=data["id"], match=match, seq=change.start + i, scored_by=by, **fields))
    Ball.objects.bulk_create(rows)
    return state


def _close_cricket(match: Match, close) -> None:
    """What ends a cricket match off the ball log: a bowl-out's winner, or calling it off."""
    kind = close.get("kind") if isinstance(close, dict) else None
    if close is not None and kind not in ("bowl_out", "abandon"):
        raise SyncError("bad_request", "Unknown ending.")
    match.bowl_out_winner = None
    if kind == "bowl_out":
        if close.get("side") not in SIDES:
            raise SyncError("bad_request", "Which side won the bowl-out?")
        match.bowl_out_winner = match.team_a if close["side"] == "a" else match.team_b
    if kind == "abandon":
        match.status = Match.Status.ABANDONED
    elif match.status == Match.Status.ABANDONED:
        match.status = Match.Status.LIVE


@transaction.atomic
def sync(
    match: Match,
    *,
    after: str | None,
    events: list[dict[str, Any]],
    undo: list[str],
    by,
    close: Any = ...,
    sender: Sender | None = None,
) -> Match:
    """Make the match's log what the phone says it is. See the module docstring."""
    match = services.lock(match)
    quick = match.is_quick
    if match.result_type == Match.ResultType.AWARDED or (
        match.status == Match.Status.ABANDONED and not quick and match.is_cricket
    ):
        raise SyncError(services.MATCH_CLOSED, "This match has been closed by an admin.")
    if sender is not None:
        _take_turn(match, sender)
    if not all(isinstance(e, dict) for e in events):
        raise SyncError("bad_request", "Events must be objects.")
    events = [e | {"id": _uuid(e.get("id"))} for e in events]
    rows = match.balls.order_by("seq") if match.is_cricket else sport_io.live_events(match)
    server = list(rows.values_list("pk", flat=True))
    change = plan(server, None if after is None else _uuid(after), events, {_uuid(u) for u in undo})
    if change.start + len(change.new) > sport_io.MAX_EVENTS:
        raise SyncError("too_long", "This match has too many events.")
    new_ids = [e["id"] for e in change.new]
    if _undone_before(match, new_ids):
        raise Conflict
    model = Ball if match.is_cricket else MatchEvent
    if model.objects.filter(pk__in=new_ids).exists():
        raise SyncError(services.BALL_ID_IN_USE, "That event belongs to another match.")

    closing = match.is_cricket and quick and close is not ...
    if not (change.drop or change.new or closing):
        return match
    state = None
    if match.is_cricket:
        if change.drop or change.new:
            state = _write_cricket(match, change, by)
        if closing:
            _close_cricket(match, close)
    else:
        _write_sport(match, change, by)
    services.recompute_match(match, state=state)
    return match


# --- Without a phone -------------------------------------------------------------------------
# Staff can settle a match that was never played. Cricket has its own ways of doing this.

UNPLAYED = ("walkover", "abandon")


def settle_unplayed(match: Match, absent: str | None, *, by) -> Match:
    """`absent` ("a" or "b") didn't turn up; None calls the match off."""
    if match.is_cricket:
        raise SyncError("bad_request", "Cricket matches are settled in the scorer.")
    if match.team_a_id is None or match.team_b_id is None:
        raise SyncError("bad_request", "Both sides have to be known first.")
    event = {"kind": "abandon"} if absent is None else {"kind": "walkover", "side": absent}
    event |= {"id": str(uuid.uuid4()), "at": int(timezone.now().timestamp() * 1000)}
    return sync(match, after=None, events=[event], undo=[], by=by)


def settled_unplayed(match: Match) -> MatchEvent | None:
    """The one event of a match that `settle_unplayed` (or the app) settled."""
    if match.is_cricket:
        return None
    events = list(sport_io.live_events(match)[:2])
    return events[0] if len(events) == 1 and events[0].data["kind"] in UNPLAYED else None


def unsettle(match: Match, *, by) -> Match:
    """It will be played after all."""
    event = settled_unplayed(match)
    if event is None:
        raise SyncError("bad_request", "This match has been played.")
    return sync(match, after=None, events=[], undo=[str(event.pk)], by=by)
