from django.conf import settings
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


@require_GET
def root(request):
    """The landing page owns "/". On Vercel a rewrite serves it before Django sees the
    request; anywhere else (development, a misrouted request) send people there."""
    url = settings.LANDING_URL
    return redirect("core:home" if url in ("", "/") else url)


@require_GET
def home(request):
    """Live: the timing tower and the featured match, the tournaments, and past champions.
    The landing page at "/" links here and shows the live score itself when a match is on."""
    from django.db.models import F, Prefetch

    from matches.models import Innings, Match
    from matches.public import official_matches, tower_rows
    from matches.public_views import _live_fragment
    from tournaments.champions import recent_champions
    from tournaments.models import Tournament
    from tournaments.tables import points_tables

    from .permissions import runs_events

    innings = Prefetch(
        "innings",
        queryset=Innings.objects.select_related("summary", "batting_team").order_by("number"),
    )
    matches = official_matches().select_related("winner").prefetch_related(innings)
    live = list(matches.filter(status__in=(Match.Status.LIVE, Match.Status.INNINGS_BREAK)))
    upcoming = list(matches.filter(status=Match.Status.SCHEDULED)[:8])
    recent = list(matches.filter(status=Match.Status.COMPLETED).order_by("-updated_at")[:6])
    shown = Tournament.objects.filter(is_public=True, organiser=None).exclude(
        status=Tournament.Status.DRAFT
    )
    tournaments = list(shown[:6])
    next_up = (
        shown.filter(status=Tournament.Status.REGISTRATION, matches=None)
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
            "is_staff": runs_events(request.user),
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
