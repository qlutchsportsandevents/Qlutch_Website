from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


@require_GET
def home(request):
    """Live, upcoming and recent public matches."""
    from matches.models import Match
    from matches.public import visible_matches
    from tournaments.models import Tournament

    from .permissions import is_admin

    matches = visible_matches()
    live = matches.filter(status__in=(Match.Status.LIVE, Match.Status.INNINGS_BREAK))
    upcoming = matches.filter(status=Match.Status.SCHEDULED)[:10]
    recent = matches.filter(status=Match.Status.COMPLETED).order_by("-updated_at")[:10]
    shown = Tournament.objects.filter(is_public=True).exclude(status=Tournament.Status.DRAFT)
    tournaments = shown[:10]
    return render(
        request,
        "core/home.html",
        {
            "live": live,
            "upcoming": upcoming,
            "recent": recent,
            "tournaments": tournaments,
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
