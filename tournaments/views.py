"""The public tournament page: teams and fixtures, grouped by stage."""

from __future__ import annotations

from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from core.permissions import is_admin
from matches.models import Match

from .models import Registration, Tournament


@require_GET
def overview(request, slug: str):
    t = get_object_or_404(Tournament, slug=slug)
    hidden = not t.is_public or t.status == Tournament.Status.DRAFT
    if hidden and not is_admin(request.user):
        raise Http404("This tournament isn't public.")
    matches = list(
        t.matches.select_related("team_a", "team_b", "stage", "group").order_by("number", "id")
    )
    stages = []
    for stage in t.stages.all():
        rows = [m for m in matches if m.stage_id == stage.pk]
        if rows:
            stages.append((stage, rows))
    loose = [m for m in matches if m.stage_id is None]
    if loose:
        stages.append((None, loose))
    teams = (
        t.registrations.filter(status=Registration.Status.APPROVED)
        .select_related("team")
        .order_by("team__name")
    )
    live = [m for m in matches if m.status in (Match.Status.LIVE, Match.Status.INNINGS_BREAK)]
    return render(
        request,
        "tournaments/overview.html",
        {"tournament": t, "stages": stages, "teams": teams, "live": live, "preview": hidden},
    )
