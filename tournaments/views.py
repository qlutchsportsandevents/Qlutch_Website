"""Public tournament pages: fixtures, the points table, and the leaderboards."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.http import urlencode
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from core.permissions import is_admin
from matches.models import Match
from stats.leaderboards import leaderboards
from teams.models import TeamMembership
from teams.services import TeamServiceError, add_players

from . import services
from .journey import captain_journey, captained_by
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


@never_cache
@require_GET
def captain(request):
    """The captain's way in: the five steps, and the one thing to do next."""
    journey = captain_journey(request.user, request.GET.get("entry", ""))
    teams = captained_by(request.user) if request.user.is_authenticated else []
    return render(request, "tournaments/captain.html", {"journey": journey, "teams": teams})


@require_GET
def overview(request, slug: str):
    def draw(t):
        """The groups filling up, until the fixtures (and their table) exist."""
        if not t.uses_spin or t.matches.exists():
            return None
        d = services.group_draw(t)
        return d if d.open or d.started else None

    def my_spins(t):
        if not request.user.is_authenticated:
            return []
        return [r for r in services.to_spin(captained_by(request.user)) if r.tournament_id == t.pk]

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
        draw=draw,
        my_spins=my_spins,
    )


@require_GET
def table(request, slug: str):
    return _page(request, slug, "table", "tournaments/table.html", tables=points_tables)


@require_GET
def leaders(request, slug: str):
    return _page(request, slug, "leaders", "tournaments/leaders.html", boards=leaderboards)


def _typed_in(team, names: str, *, by) -> list[int]:
    """Players typed on the entry form but not added yet: entering adds them too, so nobody
    is left out by missing the smaller button."""
    known = {p.display_name.casefold() for p in services.active_players(team)}
    typed = (" ".join(n.split()).casefold() for n in names.replace(",", "\n").splitlines())
    if not any(n and n not in known for n in typed):
        return []
    return [p.pk for p in add_players(team, names, by=by)]


@login_required
def register(request, slug: str):
    """A captain enters one of their teams and picks its tournament squad."""
    t = get_object_or_404(Tournament, slug=slug, is_public=True)
    captained = captained_by(request.user)
    is_open = t.status == Tournament.Status.REGISTRATION
    here = reverse("tournaments:register", args=[t.slug])
    new_team = f"{reverse('teams:new')}?{urlencode({'next': here})}"
    if (
        is_open
        and not captained
        and not TeamMembership.objects.filter(
            player__user=request.user, status=TeamMembership.Status.ACTIVE
        ).exists()
    ):
        return redirect(new_team)  # nobody's team yet: make one, then come back here
    entered = dict(t.registrations.filter(team__in=captained).values_list("team_id", "status"))
    team = None
    team_id = request.POST.get("team") or request.GET.get("team") or ""
    if team_id.isdigit():
        team = captained.filter(pk=team_id).first()
    if team is None and len(captained) == 1:
        team = captained[0]
    names = request.POST.get("names", "")
    if request.method == "POST" and team is not None:
        try:
            ids = [int(x) for x in request.POST.getlist("players")]
            with transaction.atomic():
                ids += _typed_in(team, names, by=request.user)
                reg = services.captain_register(t, team, ids, by=request.user)
        except (ValueError, TeamServiceError, services.TournamentServiceError) as exc:
            messages.error(request, getattr(exc, "message", "Pick the players again."))
        else:
            messages.success(request, f"{team.name} entered.")
            return redirect(f"{reverse('captain')}?entry={reg.pk}")
    players = services.active_players(team) if team else []
    return render(
        request,
        "tournaments/register.html",
        {
            "tournament": t,
            "teams": captained,
            "team": team,
            "entry": entered.get(team.pk) if team else None,
            "players": players,
            "open": is_open,
            "full": bool(t.max_teams)
            and t.registrations.filter(status=Registration.Status.APPROVED).count() >= t.max_teams,
            "names": names,
            "new_team": new_team,
            "here": f"{here}?team={team.pk}" if team else here,
            "Status": Registration.Status,
        },
    )


def _spin_result(draw, reg) -> dict:
    """What the captain reads once their group is known."""
    group = draw.group(reg.drawn_group)
    rivals = [r.team.name for r in group.entries if r.pk != reg.pk]
    return {"group": group.name, "rivals": rivals, "left": group.left}


@login_required
def spin(request, slug: str):
    """An approved team's captain spins for Group A or B. The group is picked and saved
    here; the page's script only acts out the answer it gets back."""
    t = get_object_or_404(Tournament, slug=slug, is_public=True)
    if t.status == Tournament.Status.DRAFT:
        raise Http404("This tournament isn't public.")
    mine = t.registrations.filter(
        team__in=captained_by(request.user), status=Registration.Status.APPROVED
    ).select_related("team")
    team_id = request.POST.get("team") or request.GET.get("team") or ""
    if team_id.isdigit():
        reg = mine.filter(team_id=team_id).first()
    else:  # no team named: one that still has to spin, if there is one
        reg = mine.order_by("drawn_group", "id").first()
    wants_json = request.headers.get("accept") == "application/json"
    if reg is None or not t.uses_spin:
        message = "Only the captain of a confirmed team can spin."
        if wants_json:
            return JsonResponse({"error": message}, status=403)
        messages.error(request, message)
        return redirect("tournaments:overview", slug=t.slug)

    if request.method == "POST":
        try:
            reg = services.spin_group(reg, by=request.user)
        except services.TournamentServiceError as exc:
            if wants_json:
                return JsonResponse({"error": exc.message}, status=409)
            messages.error(request, exc.message)
            return redirect("tournaments:overview", slug=t.slug)
        if not wants_json:
            return redirect(f"{reverse('tournaments:spin', args=[t.slug])}?team={reg.team_id}")

    draw = services.group_draw(t)
    result = _spin_result(draw, reg) if reg.drawn_group else None
    context = {"tournament": t, "reg": reg, "draw": draw, "result": result}
    if wants_json:
        return JsonResponse(
            {
                "group": reg.drawn_group,
                "result": render_to_string("tournaments/_spin_result.html", context),
                "groups": render_to_string("tournaments/_groups.html", context),
            }
        )
    if not reg.drawn_group and not draw.open:
        messages.error(request, f"{t.name} isn't spinning for groups right now.")
        return redirect("tournaments:overview", slug=t.slug)
    return render(request, "tournaments/spin.html", context)
