"""Pages about organisers: Qlutch's list of them, one organiser's people, and role links."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from core.permissions import is_admin, organises, owns_organiser
from tournaments.models import Tournament

from . import services
from .forms import OrganiserForm
from .models import AccessInvite, Organiser, OrganiserMember

Role = AccessInvite.Role


@login_required
def index(request):
    if not is_admin(request.user):
        raise PermissionDenied("Qlutch only.")
    form = OrganiserForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        organiser = services.save_organiser(form.save(commit=False), by=request.user)
        services.new_invite(Role.OWNER, organiser=organiser, by=request.user)
        messages.success(request, f"{organiser.name} added. Send its owner the link below.")
        return redirect("organisers:people", slug=organiser.slug)
    organisers = Organiser.objects.annotate(
        events=Count("tournaments", distinct=True), people=Count("members", distinct=True)
    )
    return render(request, "organisers/index.html", {"form": form, "organisers": organisers})


def _link(request, role: str, organiser: Organiser) -> dict | None:
    invite = services.current_invite(role, organiser=organiser)
    if invite is None:
        return None
    url = request.build_absolute_uri(reverse("organisers:invite", args=[invite.token]))
    return {"invite": invite, "url": url, "whatsapp": services.whatsapp_url(invite, url)}


def _change(request, organiser: Organiser) -> None:
    """The people page's buttons. Whoever gets here is an owner or an admin."""
    act = request.POST.get("action")
    admin = is_admin(request.user)
    if act == "link":
        role = Role.OWNER if request.POST.get("role") == Role.OWNER and admin else Role.MANAGER
        services.new_invite(role, organiser=organiser, by=request.user)
        messages.success(request, "New link ready. Older ones no longer work.")
    elif act == "remove":
        member = get_object_or_404(
            OrganiserMember, pk=request.POST.get("member"), organiser=organiser
        )
        services.remove_member(member, by=request.user)
        messages.success(request, f"{member.user.email} removed.")
    elif act in ("suspend", "restore") and admin:
        services.set_active(organiser, act == "restore", by=request.user)
        messages.success(request, f"{organiser.name} is {act}ed." if act == "suspend" else "Back.")
    else:
        messages.error(request, "That action isn't available.")


@login_required
def people(request, slug: str):
    organiser = get_object_or_404(Organiser, slug=slug)
    admin = is_admin(request.user)
    if not (admin or organises(request.user, organiser)):
        raise PermissionDenied("You don't work for this organiser.")
    can_edit = owns_organiser(request.user, organiser)
    here = reverse("organisers:people", args=[organiser.slug])
    saving = request.method == "POST" and request.POST.get("action") == "save"
    form = OrganiserForm(request.POST if saving else None, instance=organiser)
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied("Only an owner can change this.")
        if not saving:
            try:
                _change(request, organiser)
            except (services.OrganiserError, ValueError) as exc:
                messages.error(request, getattr(exc, "message", "That action isn't available."))
            return redirect(here if organises(request.user, organiser) or admin else "staff:index")
        if form.is_valid():
            services.save_organiser(form.save(commit=False), by=request.user)
            messages.success(request, "Saved.")
            return redirect(here)
        organiser.refresh_from_db()  # the invalid values must not show in the page's heading
    return render(
        request,
        "organisers/people.html",
        {
            "organiser": organiser,
            "members": organiser.members.select_related("user").order_by("pk"),
            "form": form,
            "here": here,
            "is_admin": admin,
            "can_edit": can_edit,
            "manager_link": _link(request, Role.MANAGER, organiser) if can_edit else None,
            "owner_link": _link(request, Role.OWNER, organiser) if admin else None,
        },
    )


@require_GET
def public(request, slug: str):
    """An organiser's own page, to send to teams. Qlutch's pages don't link to it."""
    organiser = get_object_or_404(Organiser, slug=slug, is_active=True)
    tournaments = organiser.tournaments.filter(is_public=True).exclude(
        status=Tournament.Status.DRAFT
    )
    return render(
        request, "organisers/public.html", {"organiser": organiser, "tournaments": tournaments}
    )


@never_cache
@login_required
def invite(request, token: str):
    """Open a role link. Nothing happens until they press Accept."""
    found = get_object_or_404(
        AccessInvite.objects.select_related("organiser", "tournament"), token=token
    )
    target = found.organiser or found.tournament
    if request.method == "POST":
        try:
            services.accept_invite(found, request.user)
        except services.OrganiserError as exc:
            messages.error(request, exc.message)
            return redirect("organisers:invite", token=token)
        messages.success(request, f"You're in: {target.name}.")
        return redirect("scorer:matches" if found.role == Role.SCORER else "staff:index")
    return render(
        request,
        "organisers/invite.html",
        {"invite": found, "target": target, "usable": found.usable},
    )
