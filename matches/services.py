"""Everything that changes a match goes through here. Views and the API call these
functions and only translate the errors into HTTP responses.

Write path for one ball (`record_ball`):
  lock the Match row -> idempotency check on the client-minted ball id -> seq check ->
  replay stored balls, apply the new one strictly -> insert -> `recompute_match`.

`recompute_match` is the single place that derives everything else from the ball log
(display fields on balls, innings rows, stats, status, result, version, standings). Edits,
undo, manual results and `manage.py rebuild_stats` all end by calling it.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from django.db import transaction
from django.db.models import F

from accounts.models import PlayerProfile
from core.models import audit
from scoring import BallEvent, MatchState, ResultKind, apply, replay, result_text
from stats.services import rebuild_match_stats, rebuild_standings
from tournaments.models import Registration
from tournaments.services import fill_placeholders, mark_live

from .engine_io import (
    ball_snapshot,
    build_setup,
    current_rules,
    event_fields,
    match_state,
    result_for,
    stored_events,
)
from .models import Ball, BallEditLog, Match, MatchSquad


class MatchServiceError(Exception):
    """A request the match cannot accept. `code` is stable for the UI and API."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class SeqConflict(MatchServiceError):
    """The client's view of the log is out of date: it should re-sync and retry."""

    def __init__(self, expected: int, actual: int):
        super().__init__(
            "seq_conflict",
            f"Another ball was recorded first (you sent position {expected}, "
            f"the log has {actual} entries). Refresh and try again.",
        )
        self.expected = expected
        self.actual = actual


SQUAD_LOCKED = "squad_locked"
NOT_IN_MATCH = "team_not_in_match"
BAD_SQUAD_SIZE = "bad_squad_size"
UNKNOWN_PLAYER = "unknown_player"
NOT_REGISTERED = "not_in_registered_squad"
ALREADY_STARTED = "already_started"
TEAMS_NOT_SET = "teams_not_set"
SQUAD_MISSING = "squad_missing"
BAD_RULES = "bad_rules"
NOT_STARTED = "not_started"
MATCH_CLOSED = "match_closed"
BALL_ID_IN_USE = "ball_id_in_use"
NOTHING_TO_UNDO = "nothing_to_undo"
BAD_POSITION = "bad_position"
NO_BOWL_OUT = "no_bowl_out_pending"
BAD_BALL = "bad_ball"
NOT_LAST_BALL = "not_last_ball"
BALL_UNDONE = "ball_undone"


def lock(match: Match) -> Match:
    return (
        Match.objects.select_for_update(of=("self",)).select_related("tournament").get(pk=match.pk)
    )


def _team_in_match(match: Match, team_id: int) -> None:
    if team_id not in (match.team_a_id, match.team_b_id):
        raise MatchServiceError(NOT_IN_MATCH, "That team is not playing this match.")


def _rules(match: Match):
    try:
        return current_rules(match)
    except (ValueError, TypeError) as exc:
        raise MatchServiceError(BAD_RULES, f"This match's rules are invalid: {exc}") from exc


def _closed(match: Match) -> bool:
    return match.status == Match.Status.ABANDONED or match.result_type == Match.ResultType.AWARDED


def _fields_for(event: BallEvent) -> dict:
    try:
        return event_fields(event)
    except ValueError as exc:
        raise MatchServiceError(BAD_BALL, str(exc)) from exc


# --- Before the match ---------------------------------------------------------------------


@transaction.atomic
def select_squad(
    match: Match,
    team_id: int,
    playing: Iterable[int],
    *,
    bench: Iterable[int] = (),
    captain: int | None = None,
    keeper: int | None = None,
    by=None,
) -> list[MatchSquad]:
    """Set one team's XI (in batting order) and bench. Allowed until the toss.

    Players need no account: a captain can add them by name. In a tournament they must be
    in the team's approved registration squad.
    """
    match = lock(match)
    if match.status != Match.Status.SCHEDULED:
        raise MatchServiceError(SQUAD_LOCKED, "Squads are locked once the toss has happened.")
    _team_in_match(match, team_id)
    playing, bench = list(playing), list(bench)
    size = _rules(match).players_per_side
    if not 2 <= len(playing) <= size:
        raise MatchServiceError(BAD_SQUAD_SIZE, f"Pick between 2 and {size} players to play.")
    everyone = playing + bench
    if len(set(everyone)) != len(everyone):
        raise MatchServiceError(BAD_SQUAD_SIZE, "A player is listed twice.")
    profiles = PlayerProfile.objects.in_bulk(everyone)
    if missing := [p for p in everyone if p not in profiles]:
        raise MatchServiceError(UNKNOWN_PLAYER, f"Unknown player ids: {missing}")
    if match.tournament_id:
        registered = set(
            Registration.objects.filter(
                tournament_id=match.tournament_id,
                team_id=team_id,
                status=Registration.Status.APPROVED,
            ).values_list("squad", flat=True)
        )
        if outside := [profiles[p].display_name for p in everyone if p not in registered]:
            raise MatchServiceError(
                NOT_REGISTERED,
                f"Not in the team's registered squad: {', '.join(outside)}",
            )
    match.squad.filter(team_id=team_id).delete()
    rows = [
        MatchSquad(
            match=match,
            team_id=team_id,
            player_id=p,
            is_playing=True,
            batting_order=i,
            is_captain=p == captain,
            is_keeper=p == keeper,
        )
        for i, p in enumerate(playing, start=1)
    ] + [
        MatchSquad(
            match=match, team_id=team_id, player_id=p, is_playing=False, is_captain=p == captain
        )
        for p in bench
    ]
    created = MatchSquad.objects.bulk_create(rows)
    audit(by, "select_squad", match, after={"team": team_id, "playing": playing, "bench": bench})
    return created


@transaction.atomic
def start_match(match: Match, *, toss_winner_id: int, decision: str, by=None) -> MatchState:
    """Record the toss, freeze the rules into the match, and open scoring."""
    match = lock(match)
    if not match.is_cricket:
        raise MatchServiceError(BAD_RULES, "Only cricket starts with this toss.")
    if match.status != Match.Status.SCHEDULED:
        raise MatchServiceError(ALREADY_STARTED, "The toss has already happened.")
    if not (match.team_a_id and match.team_b_id):
        raise MatchServiceError(TEAMS_NOT_SET, "Both teams must be known before the toss.")
    _team_in_match(match, toss_winner_id)
    if decision not in Match.TossDecision.values:
        raise MatchServiceError(BAD_RULES, "The toss decision must be bat or bowl.")
    for team_id in (match.team_a_id, match.team_b_id):
        if match.squad.filter(team_id=team_id, is_playing=True).count() < 2:
            raise MatchServiceError(SQUAD_MISSING, "Both teams need a playing XI first.")
    rules = _rules(match)
    match.rules_snapshot = rules.to_dict()
    match.toss_winner_id = toss_winner_id
    match.toss_decision = decision
    match.status = Match.Status.LIVE
    match.save()
    if match.tournament_id:
        mark_live(match.tournament, by=by)
    audit(by, "toss", match, after={"winner": toss_winner_id, "decision": decision})
    return recompute_match(match)


@transaction.atomic
def set_up_match(
    match: Match, playing: dict[int, list[int]], *, toss_winner_id: int, decision: str, by=None
) -> MatchState:
    """Both sides and the toss in one go, or nothing at all."""
    for team_id, players in playing.items():
        if lock(match).status != Match.Status.SCHEDULED:
            raise MatchServiceError(ALREADY_STARTED, "This match has already started.")
        select_squad(match, team_id, players, by=by)
    return start_match(match, toss_winner_id=toss_winner_id, decision=decision, by=by)


# --- Scoring ------------------------------------------------------------------------------


@dataclass(frozen=True)
class RecordResult:
    ball: Ball
    created: bool  # False when this ball id had already been stored (a retry)
    state: MatchState


def record_ball(
    match: Match,
    event: BallEvent,
    *,
    ball_id: uuid.UUID,
    expected_seq: int,
    by=None,
    client_recorded_at: datetime | None = None,
) -> RecordResult:
    """Append one event. Idempotent on `ball_id`; rejects a stale `expected_seq`.

    Raises `scoring.ScoringError` if the engine rejects the event, `SeqConflict` if the
    client is behind, and `MatchServiceError` for anything else.
    """
    with transaction.atomic():
        match = lock(match)
        existing = Ball.objects.filter(pk=ball_id).first()
        if existing is not None:
            if existing.match_id != match.pk:
                raise MatchServiceError(BALL_ID_IN_USE, "That ball id belongs to another match.")
            return RecordResult(existing, created=False, state=match_state(match))
        if BallEditLog.objects.filter(
            match=match, ball_id=ball_id, action=BallEditLog.Action.UNDO
        ).exists():
            # A late copy of a ball that was sent, then undone: never bring it back.
            raise MatchServiceError(BALL_UNDONE, "That ball was undone.")
        if match.status == Match.Status.SCHEDULED:
            raise MatchServiceError(NOT_STARTED, "Record the toss before scoring.")
        if _closed(match):
            raise MatchServiceError(MATCH_CLOSED, "This match has been closed by an admin.")
        count = match.balls.count()
        if expected_seq != count:
            raise SeqConflict(expected_seq, count)
        fields = _fields_for(event)
        setup = build_setup(match)
        state = apply(replay(setup, stored_events(match)), event)  # strict
        ball = Ball.objects.create(
            id=ball_id,
            match=match,
            seq=count,
            scored_by=by,
            client_recorded_at=client_recorded_at,
            **fields,
        )
        state = recompute_match(match, state=state)
        ball.refresh_from_db()
        return RecordResult(ball, created=True, state=state)


@transaction.atomic
def undo_last_ball(match: Match, *, by=None, expected_seq: int | None = None) -> MatchState:
    """Remove the last event. `expected_seq` (the log length the client saw) guards
    against undoing a ball another device just added."""
    match = lock(match)
    if _closed(match):
        raise MatchServiceError(MATCH_CLOSED, "This match has been closed by an admin.")
    last = match.balls.order_by("-seq").first()
    if last is None:
        raise MatchServiceError(NOTHING_TO_UNDO, "There is nothing to undo.")
    if expected_seq is not None and expected_seq != last.seq + 1:
        raise SeqConflict(expected_seq, last.seq + 1)
    _log(match, last, BallEditLog.Action.UNDO, by, before=ball_snapshot(last))
    last.delete()
    return recompute_match(match)


@transaction.atomic
def undo_ball(match: Match, ball_id: uuid.UUID, *, by=None) -> bool:
    """Undo a named ball, which must be the last one. Safe to retry: if that ball is
    already gone, nothing happens and False is returned. The offline scorer uses this, so a
    resent undo can never remove a second ball."""
    match = lock(match)
    if _closed(match):
        raise MatchServiceError(MATCH_CLOSED, "This match has been closed by an admin.")
    ball = match.balls.filter(pk=ball_id).first()
    if ball is None:
        return False
    last = match.balls.order_by("-seq").first()
    if last.pk != ball.pk:
        raise MatchServiceError(NOT_LAST_BALL, "Only the last ball can be undone.")
    _log(match, ball, BallEditLog.Action.UNDO, by, before=ball_snapshot(ball))
    ball.delete()
    recompute_match(match)
    return True


# --- Admin corrections --------------------------------------------------------------------


def _log(match, ball, action, by, *, before=None, after=None, reason="") -> None:
    BallEditLog.objects.create(
        match=match,
        ball_id=ball.pk,
        seq=ball.seq,
        editor=by,
        action=action,
        before=before,
        after=after,
        reason=reason,
    )


def preview_change(
    match: Match,
    *,
    replace: tuple[int, BallEvent] | None = None,
    delete: int | None = None,
    insert: tuple[int, BallEvent] | None = None,
) -> tuple[MatchState, MatchState]:
    """(current state, state after the change), for the admin's before/after preview.
    Nothing is saved. Replays leniently, so the preview shows any knock-on violations."""
    events = stored_events(match)
    before = match_state(match, events)
    changed = list(events)
    if replace is not None:
        seq, ev = replace
        changed[seq] = ev
    if delete is not None:
        del changed[delete]
    if insert is not None:
        seq, ev = insert
        changed.insert(seq, ev)
    return before, match_state(match, changed)


@transaction.atomic
def edit_ball(ball: Ball, event: BallEvent, *, by, reason: str) -> MatchState:
    match = lock(ball.match)
    ball = Ball.objects.get(pk=ball.pk)
    before = ball_snapshot(ball)
    for name, value in _fields_for(event).items():
        setattr(ball, name, value)
    ball.edited = True
    ball.save()
    _log(
        match,
        ball,
        BallEditLog.Action.EDIT,
        by,
        before=before,
        after=ball_snapshot(ball),
        reason=reason,
    )
    return recompute_match(match)


@transaction.atomic
def delete_ball(ball: Ball, *, by, reason: str) -> MatchState:
    match = lock(ball.match)
    ball = Ball.objects.get(pk=ball.pk)
    _log(match, ball, BallEditLog.Action.DELETE, by, before=ball_snapshot(ball), reason=reason)
    seq = ball.seq
    ball.delete()
    match.balls.filter(seq__gt=seq).update(seq=F("seq") - 1)
    return recompute_match(match)


@transaction.atomic
def insert_ball(
    match: Match,
    seq: int,
    event: BallEvent,
    *,
    by,
    reason: str,
    ball_id: uuid.UUID | None = None,
) -> MatchState:
    """Insert a missed event at position `seq`; later events move down one place."""
    match = lock(match)
    if match.status == Match.Status.SCHEDULED:
        raise MatchServiceError(NOT_STARTED, "Record the toss before scoring.")
    count = match.balls.count()
    if not 0 <= seq <= count:
        raise MatchServiceError(BAD_POSITION, f"Position {seq} is outside the log (0-{count}).")
    fields = _fields_for(event)
    match.balls.filter(seq__gte=seq).update(seq=F("seq") + 1)  # unique(seq) is deferred
    ball = Ball.objects.create(
        id=ball_id or uuid.uuid4(), match=match, seq=seq, scored_by=by, edited=True, **fields
    )
    _log(match, ball, BallEditLog.Action.INSERT, by, after=ball_snapshot(ball), reason=reason)
    return recompute_match(match)


# --- Results set by an admin --------------------------------------------------------------


@transaction.atomic
def abandon_match(match: Match, *, by, reason: str = "") -> MatchState | None:
    """Rain, light, no-show... The engine decides whether a result already stands."""
    match = lock(match)
    before = match.status
    match.status = Match.Status.ABANDONED
    match.save()
    audit(by, "abandon", match, before={"status": before}, note=reason)
    return recompute_match(match)


@transaction.atomic
def set_bowl_out_winner(match: Match, team_id: int, *, by) -> MatchState:
    match = lock(match)
    _team_in_match(match, team_id)
    if match.rules_snapshot is None:
        raise MatchServiceError(NO_BOWL_OUT, "This match has not started.")
    if result_for(match, match_state(match)).kind is not ResultKind.AWAITING_BOWL_OUT:
        raise MatchServiceError(NO_BOWL_OUT, "This match is not waiting for a bowl-out.")
    match.bowl_out_winner_id = team_id
    match.save()
    audit(by, "bowl_out_winner", match, after={"winner": team_id})
    return recompute_match(match)


@transaction.atomic
def award_match(match: Match, team_id: int, *, by, reason: str) -> MatchState | None:
    """Award the match to a team (a forfeit). Counts as a win, with no effect on NRR."""
    match = lock(match)
    _team_in_match(match, team_id)
    before = {"status": match.status, "result_type": match.result_type}
    winner = match.team_a if team_id == match.team_a_id else match.team_b
    match.result_type = Match.ResultType.AWARDED
    match.winner_id = team_id
    match.decided_by = ""
    match.result_text = f"{winner.name} awarded the match"
    match.status = Match.Status.COMPLETED
    match.save()
    audit(by, "award", match, before=before, after={"winner": team_id}, note=reason)
    return recompute_match(match)


# --- Derivation ---------------------------------------------------------------------------


def _derive_status(match: Match, state: MatchState, kind: ResultKind) -> str:
    if match.status == Match.Status.ABANDONED:
        return match.status
    if kind in (ResultKind.WIN, ResultKind.TIE):
        return Match.Status.COMPLETED
    inn = state.current
    if inn.number > 1 and not inn.deliveries and state.innings[-2].complete:
        return Match.Status.INNINGS_BREAK
    return Match.Status.LIVE


def _apply_result(match: Match, state: MatchState) -> None:
    result = result_for(match, state)
    match.status = _derive_status(match, state, result.kind)
    if result.kind in (ResultKind.IN_PROGRESS, ResultKind.AWAITING_BOWL_OUT):
        match.result_type = ""
        match.winner_id = None
        match.decided_by = ""
        match.result_text = (
            result_text(result) if result.kind is ResultKind.AWAITING_BOWL_OUT else ""
        )
        return
    names = {match.team_a_id: match.team_a.name, match.team_b_id: match.team_b.name}
    match.result_type = {
        ResultKind.WIN: Match.ResultType.WIN,
        ResultKind.TIE: Match.ResultType.TIE,
        ResultKind.NO_RESULT: Match.ResultType.NO_RESULT,
    }[result.kind]
    match.winner_id = result.winner
    match.decided_by = result.decided_by.value if result.kind is ResultKind.WIN else ""
    match.result_text = result_text(result, names.__getitem__)


def _update_ball_display(match: Match, state: MatchState) -> None:
    display = {
        d.seq: (inn.number, d.over + 1, d.ball, d.mark)
        for inn in state.innings
        for d in inn.deliveries
    }
    changed = []
    for ball in match.balls.order_by("seq"):
        new = display.get(ball.seq, (None, None, None, ""))
        old = (ball.innings_number, ball.over_number, ball.ball_in_over, ball.mark)
        if new != old:
            ball.innings_number, ball.over_number, ball.ball_in_over, ball.mark = new
            changed.append(ball)
    Ball.objects.bulk_update(changed, ["innings_number", "over_number", "ball_in_over", "mark"])


@transaction.atomic
def recompute_match(match: Match, *, state: MatchState | None = None) -> MatchState | None:
    """Derive everything about the match from its ball log and save it.

    Pass `state` only when you already have the replayed state of the current log.
    Returns None for a match that has not had its toss, or isn't cricket.
    """
    from . import sport_io

    was_final = Match.objects.filter(
        pk=match.pk, status__in=(Match.Status.COMPLETED, Match.Status.ABANDONED)
    ).exists()
    if not match.is_cricket:
        state = None
        sport_io.derive(match)
    elif match.rules_snapshot is None:
        state = None
        if match.status == Match.Status.ABANDONED:
            match.result_type = Match.ResultType.NO_RESULT
            match.result_text = "No result"
    else:
        state = state or match_state(match)
        _update_ball_display(match, state)
        if match.result_type != Match.ResultType.AWARDED:
            _apply_result(match, state)
    match.version = F("version") + 1
    match.save()
    match.refresh_from_db()
    rebuild_match_stats(match, state)
    is_final = match.status in (Match.Status.COMPLETED, Match.Status.ABANDONED)
    if match.group_id and (was_final or is_final):
        rebuild_standings(match.group)
    if match.tournament_id and (was_final or is_final):
        fill_placeholders(match.tournament)  # knockout slots that wait on this result
    return state
