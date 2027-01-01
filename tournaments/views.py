"""Public tournament pages: fixtures, the points table, and the leaderboards."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from core.permissions import can_run
from matches.models import Match
from stats.leaderboards import leaderboards
from teams.forms import TeamForm
from teams.models import TeamMembership
from teams.services import TeamServiceError, create_team

from . import services
from .journey import captain_journey, captained_by, name_team, ready
from .models import Award, Group, Registration, Stage, Tournament
from .tables import points_tables


def _page(request, slug: str, tab: str, template: str, **context):
    """Render one tab of a tournament. Drafts and private tournaments are staff-only."""
    t = get_object_or_404(Tournament.objects.select_related("rules", "organiser"), slug=slug)
    hidden = not t.is_open_to_all
    if hidden and not can_run(request.user, t):
        raise Http404("This tournament isn't public.")
    if tab == "leaders" and not t.has_leaders:
        raise Http404("This tournament has no leaderboards.")
    has_table = Group.objects.filter(stage__tournament=t).exists()
    if tab == "table" and not has_table:
        raise Http404("This tournament has no points table.")
    extra = {k: v(t) if callable(v) else v for k, v in context.items()}
    return render(
        request,
        template,
        {"tournament": t, "preview": hidden, "tab": tab, "has_table": has_table, **extra},
    )


def fixtures_by_stage(t: Tournament) -> list[tuple[Stage | None, list[Match]]]:
    """Its matches in playing order, under the stage they belong to. None: no stage."""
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
    return stages


def _fixtures(t: Tournament) -> dict:
    stages = fixtures_by_stage(t)
    live = (Match.Status.LIVE, Match.Status.INNINGS_BREAK)
    return {"stages": stages, "live": [m for _, rows in stages for m in rows if m.status in live]}


def _awards(t: Tournament) -> list[Award]:
    order = list(Award.Kind.values)
    return sorted(t.awards.select_related("player"), key=lambda a: order.index(a.kind))


@never_cache
@require_GET
def captain(request):
    """The captain's way in: the steps, and the one thing to do next."""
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


@login_required
def register(request, slug: str):
    """A captain takes a place: name a team, or pick one they have, and go on to the spin."""
    t = get_object_or_404(Tournament.objects.select_related("organiser"), slug=slug)
    if not t.is_open_to_all:
        raise Http404("This tournament isn't public.")
    captained = list(captained_by(request.user).filter(sport=t.sport))
    chosen = request.POST.get("team") or request.GET.get("team") or ""
    team = next((x for x in captained if str(x.pk) == chosen), None)
    form = TeamForm(request.POST if "name" in request.POST else None)

    if request.method == "POST":
        try:
            with transaction.atomic():
                if team is None and form.is_valid():
                    team = _named(request.user, captained, form.cleaned_data["name"], t)
                if team is not None:
                    reg = services.captain_register(t, team, by=request.user)
        except (TeamServiceError, services.TournamentServiceError) as exc:
            messages.error(request, exc.message)
            team = team if team in captained else None
        else:
            if team is None:
                messages.error(request, "Give your team a name of up to 60 letters.")
            elif services.spin_open(t) and not reg.drawn_group:
                return redirect(f"{reverse('tournaments:spin', args=[t.slug])}?team={team.pk}")
            else:
                return redirect(f"{reverse('captain')}?entry={reg.pk}")
    else:
        # Already in, or turned down: the captain page says where they stand.
        mine = services.entries_of(t, request.user).exclude(status=Registration.Status.PENDING)
        if reg := mine.order_by("status", "pk").first():
            if chosen and str(reg.team_id) != chosen:
                messages.info(
                    request, f"You can enter one team in {t.name}. Ask {t.run_by} for more."
                )
            return redirect(f"{reverse('captain')}?entry={reg.pk}")

    t.places_left = services.places_left(t)
    journey = ready(t, team or captained[0]) if captained else name_team(t)
    return render(
        request,
        "tournaments/register.html",
        {
            "tournament": t,
            "journey": journey,
            "teams": captained,
            "open": t.takes_entries,
            "full": t.places_left == 0,
            "whatsapp": t.whatsapp,
            "name": request.POST.get("name", ""),
            "in_a_team": not captained
            and TeamMembership.objects.filter(
                player__user=request.user, status=TeamMembership.Status.ACTIVE
            ).exists(),
        },
    )


def _named(user, captained, name: str, t: Tournament):
    """The team with this name: theirs if a double tap has just made it, else a new one."""
    name = " ".join(name.split())
    mine = next((x for x in captained if x.name.casefold() == name.casefold()), None)
    return mine or create_team(user, name, organiser=t.organiser, sport=t.sport)


def _spin_result(draw, reg) -> dict:
    """What the captain reads once their group is known."""
    group = draw.group(reg.drawn_group)
    rivals = [r.team.name for r in group.entries if r.pk != reg.pk]
    return {"group": group.name, "rivals": rivals, "left": group.left}


@login_required
def spin(request, slug: str):
    """The captain of a team that is in spins for Group A or B. The group is picked and saved
    here; the page's script only acts out the answer it gets back."""
    t = get_object_or_404(Tournament.objects.select_related("organiser"), slug=slug)
    if not t.is_open_to_all:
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
