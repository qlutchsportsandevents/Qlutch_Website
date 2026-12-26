"""Matches over JSON, for the app. See `matches/sync.py` for how syncing works.

GET    /api/v1/matches/              matches you can score
POST   /api/v1/matches/              make a quick match (safe to resend)
GET    /api/v1/matches/<id>/         one match with its whole log
DELETE /api/v1/matches/<id>/         delete a quick match you made
POST   /api/v1/matches/<id>/setup/   pick the sides and record the toss (tournament cricket)
POST   /api/v1/matches/<id>/names/   correct the names in a quick match
POST   /api/v1/matches/<id>/sync/    make the log what the phone says it is
"""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.urls import reverse
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from accounts.models import PlayerProfile
from core.permissions import can_score, scorer_matches
from matches import quick, services, sport_io
from matches.captain_views import squad_pool
from matches.engine_io import match_rules
from matches.models import Match
from matches.sync import Sender, SyncError, log_json, player_refs, sync

MAX_BATCH = 600
RELATED = ("team_a", "team_b", "tournament__organiser", "tournament__rules", "stage")


class QuickMatchThrottle(UserRateThrottle):
    scope = "quick_match"


class SyncThrottle(UserRateThrottle):
    scope = "sync"


def problem(code: str, detail: str, http: int, **extra) -> Response:
    return Response({"code": code, "detail": detail, **extra}, status=http)


def _match(request, pk: int) -> Match:
    match = get_object_or_404(Match.objects.select_related(*RELATED), pk=pk)
    if not can_score(request.user, match):
        raise PermissionDenied("You are not a scorer for this match.")
    return match


def summary_json(request, match: Match) -> dict[str, Any]:
    """A match in a list."""
    share = None
    if match.is_quick:
        share = reverse("shared:match", args=[match.share_code])
    elif match.tournament_id is None or match.tournament.is_open_to_all:
        share = reverse("public:live", args=[match.pk])
    return {
        "id": match.pk,
        "sport": match.sport,
        "quick": match.is_quick,
        "tournament": match.tournament.name if match.tournament else None,
        "number": match.number,
        "code": match.code,
        "venue": match.venue,
        "scheduled_at": match.scheduled_at,
        "updated_at": match.updated_at,
        "status": match.status,
        "result_text": match.result_text,
        "a": {"name": match.team_a.name},
        "b": {"name": match.team_b.name},
        "share_url": request.build_absolute_uri(share) if share else None,
    }


def _names(ids) -> dict[int, str]:
    return dict(PlayerProfile.objects.filter(pk__in=ids).values_list("pk", "display_name"))


def _close_json(match: Match) -> dict[str, str] | None:
    if match.is_cricket and match.bowl_out_winner_id:
        side = "a" if match.bowl_out_winner_id == match.team_a_id else "b"
        return {"kind": "bowl_out", "side": side}
    if match.is_cricket and match.status == Match.Status.ABANDONED:
        return {"kind": "abandon"}
    return None


def match_json(request, match: Match) -> dict[str, Any]:
    """Everything a phone needs to carry on scoring this match."""
    out = summary_json(request, match) | {"events": log_json(match), "close": _close_json(match)}
    if not match.is_cricket:
        out["rules"] = sport_io.match_rules(match)
        for side, team in (("a", match.team_a), ("b", match.team_b)):
            out[side]["pool"] = [
                {"id": p.pk, "name": p.display_name} for p in squad_pool(match, team)
            ]
        return out
    out["rules"] = match_rules(match).to_dict()
    out["toss"] = None
    if match.rules_snapshot is None:
        for side, team in (("a", match.team_a), ("b", match.team_b)):
            picked = match.squad.filter(team=team, is_playing=True).order_by("batting_order", "id")
            out[side] |= {
                "pool": [{"id": p.pk, "name": p.display_name} for p in squad_pool(match, team)],
                "picked": list(picked.values_list("player_id", flat=True)),
            }
        return out
    refs = player_refs(match)
    names = _names(refs.values())
    for side in ("a", "b"):
        out[side]["players"] = [names[pid] for ref, pid in refs.items() if ref[0] == side]
    out["toss"] = {
        "side": "a" if match.toss_winner_id == match.team_a_id else "b",
        "decision": match.toss_decision,
    }
    return out


def _sender(data: dict[str, Any]) -> Sender | None:
    """{"device": uuid, "number": n} from the request, if it says."""
    if "device" not in data:
        return None
    number = data.get("number")
    if type(number) is not int or not 0 < number < 2**53:
        raise ValueError("number")
    return Sender(uuid.UUID(str(data["device"])), number)


class Matches(APIView):
    permission_classes = (IsAuthenticated,)

    def get_throttles(self):
        return [QuickMatchThrottle()] if self.request.method == "POST" else []

    def get(self, request):
        """Yours to score, unfinished first. Admins get the same list as anyone: only what
        they were given or made, not every match on Qlutch."""
        matches = (
            Match.objects.filter(scorer_matches(request.user))
            .exclude(Q(team_a=None) | Q(team_b=None) | Q(imported_scores__isnull=False))
            .select_related(*RELATED)
            .distinct()
        )
        final = (Match.Status.COMPLETED, Match.Status.ABANDONED)
        rows = [
            *matches.exclude(status__in=final).order_by("scheduled_at", "-id")[:60],
            *matches.filter(status__in=final).order_by("-updated_at")[:40],
        ]
        return Response({"matches": [summary_json(request, m) for m in rows]})

    def post(self, request):
        if not isinstance(request.data, dict):
            return problem("bad_request", "The match couldn't be read.", 400)
        try:
            match, created = quick.create_quick_match(request.user, request.data)
        except services.MatchServiceError as exc:
            return problem(exc.code, exc.message, 400)
        match = Match.objects.select_related(*RELATED).get(pk=match.pk)
        return Response(match_json(request, match), status=201 if created else 200)


class MatchDetail(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request, pk: int):
        return Response(match_json(request, _match(request, pk)))

    def delete(self, request, pk: int):
        match = Match.objects.filter(pk=pk, created_by=request.user).first()
        if match is None:
            # Already gone, or never theirs. The same answer either way.
            return Response(status=status.HTTP_204_NO_CONTENT)
        try:
            quick.delete_quick_match(match, by=request.user)
        except services.MatchServiceError as exc:
            return problem(exc.code, exc.message, 422)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MatchSetup(APIView):
    """{"a": [player ids in batting order], "b": [...], "toss": "a", "decision": "bat"}"""

    permission_classes = (IsAuthenticated,)
    throttle_classes = (SyncThrottle,)

    def post(self, request, pk: int):
        match = _match(request, pk)
        if not match.is_cricket:
            return problem("bad_request", "This sport starts with its first point.", 400)
        data = request.data if isinstance(request.data, dict) else {}
        sides = [data.get("a"), data.get("b")]
        whole = all(
            isinstance(ids, list) and all(type(i) is int and 0 < i < 2**62 for i in ids)
            for ids in sides
        )
        if not whole or data.get("toss") not in ("a", "b"):
            return problem("bad_request", "Pick both sides and the toss.", 400)
        teams = (match.team_a_id, match.team_b_id)
        try:
            services.set_up_match(
                match,
                dict(zip(teams, sides, strict=True)),
                toss_winner_id=teams[0] if data["toss"] == "a" else teams[1],
                decision=data.get("decision", ""),
                by=request.user,
            )
        except services.MatchServiceError as exc:
            http = 409 if exc.code == services.ALREADY_STARTED else 422
            return problem(exc.code, exc.message, http)
        return Response(match_json(request, _match(request, pk)))


class MatchNames(APIView):
    """{"a": {"name", "players"}, "b": {...}}, as when the quick match was made."""

    permission_classes = (IsAuthenticated,)
    throttle_classes = (SyncThrottle,)

    def post(self, request, pk: int):
        match = _match(request, pk)
        try:
            quick.rename(
                match, request.data if isinstance(request.data, dict) else {}, by=request.user
            )
        except services.MatchServiceError as exc:
            return problem(exc.code, exc.message, 422)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MatchSync(APIView):
    """{"after": id or null, "events": [...], "undo": [ids], "close": {...} or null,
    "device": uuid, "number": n}"""

    permission_classes = (IsAuthenticated,)
    throttle_classes = (SyncThrottle,)

    def post(self, request, pk: int):
        match = _match(request, pk)
        data = request.data if isinstance(request.data, dict) else {}
        events, undo = data.get("events", []), data.get("undo", [])
        after = data.get("after")
        if (
            not isinstance(events, list)
            or not isinstance(undo, list)
            or not isinstance(after, str | None)
        ):
            return problem("bad_request", "That couldn't be read.", 400)
        if len(events) > MAX_BATCH or len(undo) > MAX_BATCH:
            return problem("too_many", f"Send up to {MAX_BATCH} events at a time.", 413)
        try:
            sender = _sender(data)
        except (TypeError, ValueError):
            return problem("bad_request", "Which phone is this?", 400)
        closing = {"close": data["close"]} if "close" in data else {}
        try:
            match = sync(
                match,
                after=after,
                events=events,
                undo=undo,
                by=request.user,
                sender=sender,
                **closing,
            )
        except SyncError as exc:
            if exc.code == "conflict":
                fresh = match_json(request, _match(request, pk))
                return problem(exc.code, exc.message, 409, match=fresh)
            http = {"bad_request": 400, "stale": 409}.get(exc.code, 422)
            return problem(exc.code, exc.message, http, event=exc.event)
        return Response(
            {"status": match.status, "result_text": match.result_text, "version": match.version}
        )
