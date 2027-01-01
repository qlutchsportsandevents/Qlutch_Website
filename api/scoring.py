"""Scoring over JSON: the offline scorer's sync target (and the native apps', later).

    GET  /api/v1/matches/<id>/scoring/   the snapshot the offline scorer starts from
    POST /api/v1/matches/<id>/balls/     {"id", "expected_seq", "event"} -> append one ball
    POST /api/v1/matches/<id>/undo/      {"ball_id"} -> undo that ball if it is the last

Every write is safe to resend. A ball id that is already stored answers 200 with the
stored ball; an undo of a ball that is already gone answers 200 with `undone: false`.
The same services as the scorer pages do the work, so the engine checks each ball.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import can_score
from matches import services
from matches.engine_io import match_state
from matches.models import Match
from matches.offline import event_from_json, scoring_snapshot
from matches.scorer import friendly_error, player_names
from scoring import ScoringError


def _match(request, pk: int) -> Match:
    match = get_object_or_404(Match.objects.select_related("team_a", "team_b"), pk=pk)
    if not can_score(request.user, match):
        raise PermissionDenied("You are not a scorer for this match.")
    if not match.is_cricket:
        raise NotFound("Only cricket is scored ball by ball.")
    return match


def _problem(code: str, detail: str, http: int, **extra) -> Response:
    return Response({"code": code, "detail": detail, **extra}, status=http)


class ScoringSnapshot(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request, pk: int):
        match = _match(request, pk)
        if match.rules_snapshot is None:
            return _problem("not_started", "Record the toss before scoring.", 409)
        return Response(scoring_snapshot(match, match_state(match), player_names(match)))


class RecordBall(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request, pk: int):
        match = _match(request, pk)
        data = request.data
        try:
            ball_id = uuid.UUID(str(data.get("id", "")))
            expected = int(data.get("expected_seq"))
            event = event_from_json(data.get("event"))
        except (TypeError, ValueError) as exc:
            return _problem("bad_request", f"That ball couldn't be read: {exc}", 400)
        recorded_at = None
        if raw := data.get("recorded_at"):
            recorded_at = parse_datetime(str(raw)) if isinstance(raw, str) else None
            if not isinstance(recorded_at, datetime):
                recorded_at = None
        try:
            result = services.record_ball(
                match,
                event,
                ball_id=ball_id,
                expected_seq=expected,
                by=request.user,
                client_recorded_at=recorded_at,
            )
        except services.SeqConflict as exc:
            return _problem(exc.code, exc.message, 409, server_seq=exc.actual)
        except services.MatchServiceError as exc:
            return _problem(exc.code, exc.message, 422)
        except ScoringError as exc:
            message = friendly_error(exc.code, exc.message, player_names(match), event)
            return _problem(exc.code, message, 422)
        return Response(
            {"id": str(result.ball.pk), "seq": result.ball.seq, "created": result.created},
            status=status.HTTP_201_CREATED if result.created else status.HTTP_200_OK,
        )


class UndoBall(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request, pk: int):
        match = _match(request, pk)
        try:
            ball_id = uuid.UUID(str(request.data.get("ball_id", "")))
        except ValueError:
            return _problem("bad_request", "Say which ball to undo.", 400)
        try:
            undone = services.undo_ball(match, ball_id, by=request.user)
        except services.MatchServiceError as exc:
            return _problem(exc.code, exc.message, 409)
        return Response({"undone": undone, "seq": match.balls.count()})
