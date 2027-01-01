"""Everything that changes organisers and who works for them."""

from __future__ import annotations

from urllib.parse import quote

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from accounts.models import User
from core.models import audit

from .models import AccessInvite, Organiser, OrganiserMember


class OrganiserError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


Role = AccessInvite.Role


@transaction.atomic
def save_organiser(organiser: Organiser, *, by: User) -> Organiser:
    created = organiser.pk is None
    if created:
        organiser.created_by = by
    organiser.save()
    audit(by, "create_organiser" if created else "edit_organiser", organiser)
    return organiser


@transaction.atomic
def set_active(organiser: Organiser, active: bool, *, by: User) -> Organiser:
    """Suspend an organiser (their pages disappear and nothing can be changed), or undo it."""
    organiser.is_active = active
    organiser.save(update_fields=["is_active", "updated_at"])
    audit(by, "organiser_active", organiser, after={"active": active})
    return organiser


def current_invite(role: str, *, organiser=None, tournament=None) -> AccessInvite | None:
    invites = AccessInvite.objects.filter(
        role=role,
        organiser=organiser,
        tournament=tournament,
        expires_at__gt=timezone.now(),
        uses__lt=F("max_uses"),
    )
    return invites.order_by("-pk").first()


@transaction.atomic
def new_invite(role: str, *, by: User, organiser=None, tournament=None) -> AccessInvite:
    """A fresh link. Older ones for the same job stop working, so a leaked link can be killed."""
    AccessInvite.objects.filter(
        role=role, organiser=organiser, tournament=tournament, expires_at__gt=timezone.now()
    ).update(expires_at=timezone.now())
    invite = AccessInvite.objects.create(
        role=role,
        organiser=organiser,
        tournament=tournament,
        created_by=by,
        # A crew of scorers can share one link; running the place is one person per link.
        max_uses=20 if role == Role.SCORER else 1,
    )
    audit(by, "new_access_invite", organiser or tournament, after={"role": role})
    return invite


@transaction.atomic
def accept_invite(invite: AccessInvite, user: User) -> AccessInvite:
    """Give `user` the invite's role. Opening your own link twice doesn't use it up twice."""
    from tournaments.models import TournamentScorer

    invite = (
        AccessInvite.objects.select_for_update(of=("self",))
        .select_related("organiser", "tournament")
        .get(pk=invite.pk)
    )
    if invite.role == Role.SCORER:
        held = TournamentScorer.objects.filter(
            tournament=invite.tournament, user=user, active=True
        ).exists()
    else:
        member = OrganiserMember.objects.filter(organiser=invite.organiser, user=user).first()
        # A manager can become an owner by link, but an owner is never made a manager by one.
        held = member is not None and member.role in (invite.role, Role.OWNER)
    if held:
        return invite
    if not invite.usable:
        raise OrganiserError("invite_expired", "This link has expired. Ask for a new one.")
    if invite.role == Role.SCORER:
        TournamentScorer.objects.update_or_create(
            tournament=invite.tournament,
            user=user,
            defaults={"active": True, "assigned_by": invite.created_by},
        )
    else:
        OrganiserMember.objects.update_or_create(
            organiser=invite.organiser, user=user, defaults={"role": invite.role}
        )
    AccessInvite.objects.filter(pk=invite.pk).update(uses=F("uses") + 1)
    audit(user, "accept_access_invite", invite.organiser or invite.tournament, note=invite.role)
    return invite


@transaction.atomic
def remove_member(member: OrganiserMember, *, by: User) -> None:
    owners = OrganiserMember.objects.select_for_update().filter(
        organiser=member.organiser, role=OrganiserMember.Role.OWNER
    )
    if member.role == OrganiserMember.Role.OWNER and len(owners) == 1:
        raise OrganiserError("last_owner", "An organiser needs at least one owner.")
    audit(by, "remove_organiser_member", member.organiser, before={"user": member.user_id})
    member.delete()


def whatsapp_url(invite: AccessInvite, url: str) -> str:
    target = invite.organiser or invite.tournament
    job = "score" if invite.role == Role.SCORER else "run"
    return f"https://wa.me/?text={quote(f'Help {job} {target.name} on Qlutch: {url}', safe='')}"
