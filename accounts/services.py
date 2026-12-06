"""Accounts: the one place a signed-in user gets their PlayerProfile."""

from __future__ import annotations

from django.db import transaction

from core.models import audit

from .models import PlayerProfile, User


def _name_from_email(email: str) -> str:
    local = email.split("@", 1)[0].replace(".", " ").replace("_", " ")
    return local.title()[:60] or "Player"


@transaction.atomic
def ensure_profile(user: User, name: str = "") -> PlayerProfile:
    """The user's player profile, created on first sign-in (named from Google, else email)."""
    try:
        return user.player
    except PlayerProfile.DoesNotExist:
        pass
    name = (name or user.get_full_name() or _name_from_email(user.email)).strip()[:60]
    profile = PlayerProfile.objects.create(user=user, display_name=name)
    audit(user, "create_profile", profile)
    return profile


def find_or_create_google_user(*, email: str, name: str = "") -> tuple[User, bool]:
    """For the token exchange: the account for this (Google-verified) email."""
    user = User.objects.filter(email__iexact=email).first()
    created = user is None
    if created:
        user = User.objects.create_user(email)  # no usable password: Google only
    ensure_profile(user, name)
    return user, created
