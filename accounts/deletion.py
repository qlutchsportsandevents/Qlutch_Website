"""Deleting your own account: from the app, or at /delete-account/."""

from __future__ import annotations

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import ProtectedError, Q

from core.models import AuditLog, audit, unique_slug
from matches.models import Match
from matches.quick import delete_quick_match

from .models import PlayerProfile, User

FORMER_PLAYER = "Former player"


def _forget_player(profile: PlayerProfile) -> None:
    """Remove the player, or if they're on a scorecard others share, everything but the score."""
    if profile.photo:
        photo = profile.photo
        transaction.on_commit(lambda: photo.storage.delete(photo.name))
    try:
        with transaction.atomic():
            profile.delete()
        return
    except ProtectedError:
        pass
    profile.memberships.all().delete()
    blank = PlayerProfile(pk=profile.pk, created_at=profile.created_at)
    blank.display_name = FORMER_PLAYER
    blank.slug = unique_slug(PlayerProfile, FORMER_PLAYER)
    blank.save(force_update=True)


@transaction.atomic
def delete_account(user: User) -> None:
    """Gone for good: the sign-in, their details, and the quick matches they scored.

    Tournament scorecards stay, because they are the other players' record too, but the name
    on them becomes "Former player".
    """
    email = user.email
    about = Q(content_type=ContentType.objects.get_for_model(User), object_id=str(user.pk))
    for match in Match.objects.filter(created_by=user).exclude(share_code=None):
        kind = ContentType.objects.get_for_model(Match)
        about |= Q(content_type=kind, object_id=str(match.pk))
        delete_quick_match(match, by=None)

    profile = PlayerProfile.objects.filter(user=user).first()
    if profile is not None:
        kind = ContentType.objects.get_for_model(PlayerProfile)
        about |= Q(content_type=kind, object_id=str(profile.pk))
        _forget_player(profile)
    # The log keeps what happened and when, not who they were.
    AuditLog.objects.filter(about).update(object_repr="deleted", before=None, after=None, note="")
    AuditLog.objects.filter(note__icontains=email).update(note="")
    AuditLog.objects.filter(object_repr__icontains=email).update(object_repr="deleted")

    entry = audit(None, "delete_account", user)
    AuditLog.objects.filter(pk=entry.pk).update(object_repr="deleted")
    user.delete()
