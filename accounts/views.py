"""Your own profile (/me/) and public player pages (/p/<slug>/)."""

from __future__ import annotations

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db.models import Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from core.models import Sport, audit
from core.permissions import can_see_phone, runs_events, scorer_matches
from matches.models import Match
from stats.leaderboards import career
from teams.models import TeamMembership
from tournaments.journey import captain_journey

from . import app_sign_in as app
from .deletion import delete_account as delete_account_for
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
        Match.objects.filter(status=Match.Status.SCHEDULED, sport=Sport.CRICKET)
        .filter(Q(team_a__in=captained) | Q(team_b__in=captained))
        .select_related("team_a", "team_b")
        .order_by("scheduled_at", "id")[:5]
    )
    memberships = _teams(profile)
    staff = runs_events(request.user)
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
    profile = get_object_or_404(PlayerProfile, slug=slug, casual=False)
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


@login_required
@require_http_methods(["GET", "POST"])
def app_sign_in(request):
    """The phone app opens this in the browser. Continuing sends a sign-in code back to it.

    It takes a tap, so a link can't sign someone's app in without them noticing.
    """
    challenge, state = request.GET.get("challenge", ""), request.GET.get("state", "")
    if not (app.CHALLENGE.fullmatch(challenge) and app.STATE.fullmatch(state)):
        return HttpResponseBadRequest("Open this page from the Qlutch app.")
    if request.method == "POST":
        ensure_profile(request.user)
        return app.back_to_app(request.user, challenge, state)
    return render(request, "accounts/app_sign_in.html")


@require_http_methods(["GET", "POST"])
def delete_account(request):
    """Public, so someone who has already removed the app can find it."""
    if request.method == "POST" and request.user.is_authenticated:
        if request.POST.get("sure") == "yes":
            user = request.user
            logout(request)
            delete_account_for(user)
            messages.success(request, "Your account has been deleted.")
            return redirect("accounts:delete_account")
        messages.error(request, "Tick the box to confirm.")
    return render(request, "accounts/delete_account.html", {"whatsapp": settings.QLUTCH_WHATSAPP})


@require_GET
def privacy(request):
    return render(request, "accounts/privacy.html", {"whatsapp": settings.QLUTCH_WHATSAPP})


@require_GET
def rules(request):
    """What people may put online. The app asks them to agree to it before they share."""
    return render(request, "accounts/rules.html", {"whatsapp": settings.QLUTCH_WHATSAPP})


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
            from_app=url.startswith("/app/sign-in/"),
            entering=url.startswith(("/captain/", "/teams/new/", "/t/")),
            **kwargs,
        )
