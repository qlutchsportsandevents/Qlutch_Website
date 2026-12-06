"""Public tournament pages: fixtures, the points table, and the leaderboards."""

from __future__ import annotations

from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from core.permissions import is_admin
from matches.models import Match
from stats.leaderboards import leaderboards

from .models import Award, Group, Registration, Tournament
from .tables import points_tables


def _page(request, slug: str, tab: str, template: str, **context):
    """Render one tab of a tournament. Drafts and private tournaments are staff-only."""
    t = get_object_or_404(Tournament.objects.select_related("rules"), slug=slug)
    hidden = not t.is_public or t.status == Tournament.Status.DRAFT
    if hidden and not is_admin(request.user):
        raise Http404("This tournament isn't public.")
    has_table = Group.objects.filter(stage__tournament=t).exists()
    if tab == "table" and not has_table:
        raise Http404("This tournament has no points table.")
    extra = {k: v(t) if callable(v) else v for k, v in context.items()}
    return render(
        request,
        template,
        {"tournament": t, "preview": hidden, "tab": tab, "has_table": has_table, **extra},
    )


def _fixtures(t: Tournament) -> dict:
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
    return {
        "stages": stages,
        "live": [m for m in matches if m.status in (Match.Status.LIVE, Match.Status.INNINGS_BREAK)],
    }


def _awards(t: Tournament) -> list[Award]:
    order = list(Award.Kind.values)
    return sorted(t.awards.select_related("player"), key=lambda a: order.index(a.kind))


@require_GET
def overview(request, slug: str):
    def teams(t):
        return (
            t.registrations.filter(status=Registration.Status.APPROVED)
            .select_related("team")
            .order_by("team__name")
        )

    return _page(
        request,
        slug,
        "fixtures",
        "tournaments/overview.html",
        fixtures=_fixtures,
        teams=teams,
        awards=_awards,
    )


@require_GET
def table(request, slug: str):
    return _page(request, slug, "table", "tournaments/table.html", tables=points_tables)


@require_GET
def leaders(request, slug: str):
    return _page(request, slug, "leaders", "tournaments/leaders.html", boards=leaderboards)
