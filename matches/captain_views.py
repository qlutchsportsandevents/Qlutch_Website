"""A captain picks their XI for a match before the toss. Only signed-in players can play."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import PlayerProfile
from core.permissions import is_captain
from teams.models import TeamMembership
from tournaments.models import Registration

from . import services
from .engine_io import current_rules
from .models import Match


def squad_pool(match: Match, team) -> list[PlayerProfile]:
    """Who can be picked: the approved tournament squad, or the team's current players."""
    if match.tournament_id:
        reg = Registration.objects.filter(
            tournament_id=match.tournament_id, team=team, status=Registration.Status.APPROVED
        ).first()
        if reg is not None:
            return list(reg.squad.select_related("user").order_by("display_name"))
    ids = team.memberships.filter(status=TeamMembership.Status.ACTIVE).values("player")
    return list(PlayerProfile.objects.filter(pk__in=ids).order_by("display_name"))


@login_required
def squad(request, pk: int):
    match = get_object_or_404(Match.objects.select_related("team_a", "team_b"), pk=pk)
    if not match.is_cricket:
        raise Http404("Only cricket has an XI to pick.")
    teams = [t for t in (match.team_a, match.team_b) if is_captain(request.user, t)]
    if not teams:
        raise PermissionDenied("Only the captains of these teams can pick the XI.")
    team = teams[0]
    if len(teams) == 2 and request.GET.get("team") == str(match.team_b_id):
        team = match.team_b
    picked = list(
        match.squad.filter(team=team, is_playing=True)
        .order_by("batting_order", "id")
        .values_list("player_id", flat=True)
    )
    if request.method == "POST":
        try:
            ids = [int(x) for x in request.POST.getlist("players")]
            services.select_squad(match, team.pk, ids, by=request.user)
        except ValueError:
            messages.error(request, "Pick the players again.")
        except services.MatchServiceError as exc:
            messages.error(request, exc.message)
            picked = [int(x) for x in request.POST.getlist("players") if x.isdigit()]
        else:
            messages.success(request, f"{team.name} XI saved.")
            return redirect("public:captain_squad", pk=match.pk)
    pool = squad_pool(match, team)
    return render(
        request,
        "matches/captain_squad.html",
        {
            "match": match,
            "team": team,
            "other": next((t for t in teams if t != team), None),
            "pool": pool,
            "picked": set(picked),
            "size": current_rules(match).players_per_side,
            "locked": match.status != Match.Status.SCHEDULED,
        },
    )
