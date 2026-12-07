from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


@require_GET
def home(request):
    """The front door. With a match live it leads with the timing tower and the featured
    match; with nothing live it is the landing page: what Qlutch is, the next tournament
    taking entries, the tournaments, and past champions."""
    from django.db.models import F, Prefetch

    from matches.models import Innings, Match
    from matches.public import tower_rows, visible_matches
    from matches.public_views import _live_fragment
    from tournaments.champions import recent_champions
    from tournaments.models import Tournament
    from tournaments.tables import points_tables

    from .permissions import is_admin

    innings = Prefetch(
        "innings",
        queryset=Innings.objects.select_related("summary", "batting_team").order_by("number"),
    )
    matches = visible_matches().select_related("winner").prefetch_related(innings)
    live = list(matches.filter(status__in=(Match.Status.LIVE, Match.Status.INNINGS_BREAK)))
    upcoming = list(matches.filter(status=Match.Status.SCHEDULED)[:8])
    recent = list(matches.filter(status=Match.Status.COMPLETED).order_by("-updated_at")[:6])
    shown = Tournament.objects.filter(is_public=True).exclude(status=Tournament.Status.DRAFT)
    tournaments = list(shown[:6])
    next_up = (
        shown.filter(status=Tournament.Status.REGISTRATION)
        .order_by(F("starts_on").asc(nulls_last=True), "pk")
        .first()
    )
    leading = next((t for t in tournaments if t.status == Tournament.Status.LIVE), None)
    standings = None
    if leading is not None:
        tables = points_tables(leading)
        standings = tables[0] if tables else None
    featured = live[0] if live else None
    return render(
        request,
        "core/home.html",
        {
            "tower": tower_rows(live, upcoming, recent),
            "featured": featured,
            "featured_html": _live_fragment(featured) if featured else "",
            "tournaments": tournaments,
            "leading": leading,
            "standings": standings,
            "next_up": next_up,
            "champions": recent_champions(),
            "is_staff": is_admin(request.user),
        },
    )


@never_cache
@require_GET
def healthz(request):
    """Liveness + database check, used by Render's health check."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        return JsonResponse({"status": "error", "database": "unreachable"}, status=503)
    return JsonResponse({"status": "ok", "database": "ok"})


@require_GET
def service_worker(request):
    """Served from the site root so it can control /score/ pages (M8)."""
    from django.templatetags.static import static

    response = render(
        request,
        "pwa/sw.js",
        {"static_prefix": static("")},
        content_type="text/javascript; charset=utf-8",
    )
    response["Cache-Control"] = "no-cache"
    return response


@require_GET
def manifest(request):
    response = render(request, "pwa/manifest.webmanifest", content_type="application/manifest+json")
    response["Cache-Control"] = "public, max-age=3600"
    return response
