"""Team pages: public team page, create, manage (captain), and joining by invite link."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from accounts.models import PlayerProfile
from core.permissions import can_manage_team, is_captain
from tournaments.models import Registration, Tournament

from . import services
from .forms import TeamForm
from .models import Team, TeamInvite


@require_GET
def detail(request, slug: str):
    team = get_object_or_404(Team, slug=slug)
    entries = (
        Registration.objects.filter(team=team, status=Registration.Status.APPROVED)
        .exclude(tournament__status=Tournament.Status.DRAFT)
        .filter(tournament__is_public=True)
        .select_related("tournament")
        .order_by("-tournament__starts_on", "-id")
    )
    return render(
        request,
        "teams/detail.html",
        {
            "team": team,
            "members": services.active_members(team),
            "entries": entries,
            "can_manage": can_manage_team(request.user, team),
        },
    )


@login_required
def new(request):
    form = TeamForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            team = services.create_team(
                request.user, form.cleaned_data["name"], form.cleaned_data["home_area"]
            )
        except services.TeamServiceError as exc:
            form.add_error("name", exc.message)
        else:
            messages.success(request, f"{team.name} is yours. Share the invite link next.")
            return redirect("teams:manage", slug=team.slug)
    return render(request, "teams/new.html", {"form": form})


def _managed(request, slug: str) -> Team:
    team = get_object_or_404(Team, slug=slug)
    if not can_manage_team(request.user, team):
        raise PermissionDenied("Only the captain can manage the team.")
    return team


@login_required
def manage(request, slug: str):
    team = _managed(request, slug)
    form = TeamForm(request.POST or None, initial={"name": team.name, "home_area": team.home_area})
    if request.method == "POST" and form.is_valid():
        try:
            services.update_team(
                team,
                name=form.cleaned_data["name"],
                home_area=form.cleaned_data["home_area"],
                by=request.user,
            )
        except services.TeamServiceError as exc:
            form.add_error("name", exc.message)
        else:
            messages.success(request, "Team saved.")
            return redirect("teams:manage", slug=team.slug)
    invite = services.current_invite(team)
    join_url = (
        request.build_absolute_uri(reverse("teams:join", args=[invite.token])) if invite else ""
    )
    members = services.active_members(team)
    return render(
        request,
        "teams/manage.html",
        {
            "team": team,
            "form": form,
            "members": members,
            "not_signed_in": [m for m in members if m.player.user_id is None],
            "invite": invite,
            "join_url": join_url,
            "whatsapp": services.whatsapp_url(invite, join_url) if invite else "",
        },
    )


@login_required
@require_POST
def action(request, slug: str):
    team = get_object_or_404(Team, slug=slug)
    act = request.POST.get("action")
    me = getattr(request.user, "player", None)
    leaving = act == "leave" and me is not None
    if not leaving and not can_manage_team(request.user, team):
        raise PermissionDenied("Only the captain can manage the team.")
    try:
        if act == "invite":
            services.new_invite(team, by=request.user)
            messages.success(request, "New invite link ready. Older links no longer work.")
        elif leaving:
            services.remove_member(team, me, by=request.user)
            messages.success(request, f"You've left {team.name}.")
            return redirect("accounts:me")
        else:
            player = get_object_or_404(PlayerProfile, pk=request.POST.get("player"))
            if act == "captain":
                services.transfer_captaincy(team, player, by=request.user)
                messages.success(request, f"{player.display_name} is now captain.")
                if not can_manage_team(request.user, team):
                    return redirect("teams:detail", slug=team.slug)
            elif act in ("vice", "player"):
                services.set_role(team, player, act, by=request.user)
                messages.success(request, f"{player.display_name}: role updated.")
            elif act == "remove":
                services.remove_member(team, player, by=request.user)
                messages.success(request, f"{player.display_name} removed.")
            else:
                messages.error(request, "That action isn't available.")
    except services.TeamServiceError as exc:
        messages.error(request, exc.message)
    except ValueError:
        messages.error(request, "That action isn't available.")
    if act == "leave":
        return redirect("teams:detail", slug=team.slug)
    return redirect("teams:manage", slug=team.slug)


@login_required
def join(request, token: str):
    invite = get_object_or_404(TeamInvite.objects.select_related("team"), token=token)
    team = invite.team
    member = team.memberships.filter(player__user=request.user, status="active").exists()
    if request.method == "POST":
        try:
            services.join_team(invite, request.user)
        except services.TeamServiceError as exc:
            messages.error(request, exc.message)
            return redirect("teams:join", token=token)
        messages.success(request, f"Welcome to {team.name}!")
        return redirect("teams:detail", slug=team.slug)
    return render(
        request,
        "teams/join.html",
        {
            "team": team,
            "invite": invite,
            "member": member,
            "captain": next(
                (m.player for m in services.active_members(team) if m.role == "captain"), None
            ),
            "is_captain": is_captain(request.user, team),
        },
    )
