"""People other than Qlutch who run tournaments here.

A tournament with no organiser is run by Qlutch itself, and only Qlutch admins can touch it.
An organiser's members run that organiser's tournaments and nobody else's
(`core.permissions.can_run`).
"""

import secrets
from datetime import timedelta

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from core.models import SluggedModel, TimeStampedModel


class Organiser(SluggedModel):
    name = models.CharField(max_length=80)
    whatsapp = models.CharField(
        max_length=15,
        validators=[RegexValidator(r"^\d{10,15}$", "Digits only, with the country code.")],
        help_text="Where captains message them. Digits with the country code, e.g. 919876543210.",
    )
    email = models.EmailField(help_text="Hears about new entries.")
    is_active = models.BooleanField(
        default=True, help_text="Off: their pages are hidden and they can't change anything."
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def slug_source(self) -> str:
        return self.name


class OrganiserMember(TimeStampedModel):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        MANAGER = "manager", "Manager"

    organiser = models.ForeignKey(Organiser, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="organising"
    )
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.MANAGER)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organiser", "user"], name="one_membership_per_person")
        ]

    def __str__(self) -> str:
        return f"{self.user} ({self.get_role_display()}, {self.organiser})"


def _token() -> str:
    return secrets.token_urlsafe(16)


def _expiry():
    return timezone.now() + timedelta(days=7)


class AccessInvite(TimeStampedModel):
    """A link that gives whoever opens it (signed in) a role: /invite/<token>/.

    Organisers hand out links instead of typing emails, so nobody can use the site to find
    out who has an account.
    """

    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        MANAGER = "manager", "Manager"
        SCORER = "scorer", "Scorer"

    token = models.CharField(max_length=32, unique=True, default=_token, editable=False)
    role = models.CharField(max_length=10, choices=Role.choices)
    organiser = models.ForeignKey(
        Organiser, null=True, blank=True, on_delete=models.CASCADE, related_name="invites"
    )
    tournament = models.ForeignKey(
        "tournaments.Tournament",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="access_invites",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    expires_at = models.DateTimeField(default=_expiry)
    max_uses = models.PositiveSmallIntegerField(default=1)
    uses = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            # A scorer link is for one tournament; an owner or manager link for one organiser.
            models.CheckConstraint(
                condition=(
                    Q(role="scorer", tournament__isnull=False, organiser__isnull=True)
                    | Q(
                        role__in=["owner", "manager"],
                        tournament__isnull=True,
                        organiser__isnull=False,
                    )
                ),
                name="access_invite_has_one_target",
            )
        ]

    def __str__(self) -> str:
        return f"{self.get_role_display()} link for {self.organiser or self.tournament}"

    @property
    def usable(self) -> bool:
        return self.uses < self.max_uses and timezone.now() < self.expires_at
