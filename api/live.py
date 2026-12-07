"""GET /api/v1/live/: every match being played now, as JSON, for the landing page's score card.

Public and read-only, so any origin may read it (the landing page runs on its own port in
development). The ETag is the live matches' ids and versions: an unchanged board answers
304 before anything is replayed.
"""

from __future__ import annotations

from typing import Any

from django.http import HttpResponseNotModified, JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_GET

from core.templatetags.qlutch import team_code
from matches.models import Match
from matches.public import live_screen, visible_matches

LIVE = (Match.Status.LIVE, Match.Status.INNINGS_BREAK)


def _card(match: Match) -> dict[str, Any]:
    screen = live_screen(match)
    batting = screen.inn.batting_team if screen.inn is not None else None
    teams = [
        {"name": t.name, "code": team_code(t), "batting": t.pk == batting}
        for t in (match.team_a, match.team_b)
    ]
    return {
        "id": match.pk,
        "url": reverse("public:live", args=[match.pk]),
        "tournament": match.tournament.name if match.tournament else "Friendly",
        "number": match.number,
        "venue": match.venue or "",
        "status": match.status,
        "teams": teams,
        "score": screen.score,
        "batters": screen.batters,
        "bowler": screen.bowler,
        "over": [{"mark": c.mark, "tone": c.tone} for c in screen.over_cells],
    }


def _headers(response):
    response["Access-Control-Allow-Origin"] = "*"
    response["Cache-Control"] = "no-cache"
    return response


@require_GET
def live_feed(request):
    matches = visible_matches().filter(status__in=LIVE).order_by("pk")
    etag = '"live-' + "-".join(f"{pk}.{v}" for pk, v in matches.values_list("pk", "version")) + '"'
    if request.headers.get("If-None-Match") == etag:
        return _headers(HttpResponseNotModified())
    response = JsonResponse({"matches": [_card(m) for m in matches]})
    response["ETag"] = etag
    return _headers(response)
