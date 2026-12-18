"""Your own profile (/me/) and public player pages (/p/<slug>/)."""

from __future__ import annotations

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET

from core.models import audit
from core.permissions import can_see_phone, is_admin, scorer_matches
from matches.models import Match
from stats.leaderboards import career
from teams.models import TeamMembership
from tournaments.journey import captain_journey

from .forms import ProfileForm
from .models import PlayerProfile
from .services import ensure_profile


def _teams(profile: PlayerProfile):
    return (
        profile.memberships.filter(status=TeamMembership.Status.ACTIVE)
        .select_related("team")
        .order_by("team__name")
    )


@login_required
def me(request):
    profile = ensure_profile(request.user)
    form = ProfileForm(request.POST or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        before = {f: form.initial.get(f) for f in form.changed_data if f != "phone"}
        form.save()
        audit(request.user, "edit_profile", profile, before=before)
        messages.success(request, "Profile saved.")
        return redirect("accounts:me")
    scoring = (
        Match.objects.filter(scorer_matches(request.user))
        .exclude(status__in=(Match.Status.COMPLETED, Match.Status.ABANDONED))
        .exists()
    )
    captained = profile.memberships.filter(
        status=TeamMembership.Status.ACTIVE, role=TeamMembership.Role.CAPTAIN
    ).values("team")
    to_pick = (
        Match.objects.filter(status=Match.Status.SCHEDULED)
        .filter(Q(team_a__in=captained) | Q(team_b__in=captained))
        .select_related("team_a", "team_b")
        .order_by("scheduled_at", "id")[:5]
    )
    memberships = _teams(profile)
    staff = is_admin(request.user)
    # A captain, or someone with no team yet who isn't here to run matches. A player in
    # someone else's team has no steps to take.
    on_the_way = captained.exists() or not (memberships or staff or scoring)
    return render(
        request,
        "accounts/me.html",
        {
            "journey": captain_journey(request.user) if on_the_way else None,
            "profile": profile,
            "form": form,
            "memberships": memberships,
            "scoring": scoring,
            "to_pick": to_pick,
            "is_staff": staff,
        },
    )


@require_GET
def player(request, slug: str):
    profile = get_object_or_404(PlayerProfile, slug=slug)
    return render(
        request,
        "accounts/player.html",
        {
            "profile": profile,
            "memberships": _teams(profile),
            "career": career(profile),
            "show_phone": bool(profile.phone) and can_see_phone(request.user, profile),
            "is_me": profile.user_id is not None and profile.user_id == request.user.pk,
        },
    )


#: (what the browser calls itself, the app's name)
IN_APP_BROWSERS = (("Instagram", "Instagram"), ("FBAN", "Facebook"), ("FBAV", "Facebook"))


class SignInView(LoginView):
    """Google for players; a tucked-away email + password form for staff and demo accounts."""

    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        agent = self.request.headers.get("User-Agent", "")
        url = self.get_redirect_url()
        return super().get_context_data(
            google_ready=bool(settings.GOOGLE_CLIENT_ID),
            # Google refuses to sign anyone in inside another app's own browser.
            in_app=next((app for mark, app in IN_APP_BROWSERS if mark in agent), ""),
            joining=url.startswith("/join/"),
            entering=url.startswith(("/captain/", "/teams/new/", "/t/")),
            **kwargs,
        )
