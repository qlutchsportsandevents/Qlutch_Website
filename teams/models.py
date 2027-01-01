import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from core.models import SluggedModel, Sport, TimeStampedModel


class Team(SluggedModel):
    class Kind(models.TextChoices):
        CLUB = "club", "Team"
        ENTRY = "entry", "Player or pair"
        CASUAL = "casual", "Made for one match"

    name = models.CharField(max_length=60)
    sport = models.CharField(max_length=20, choices=Sport.choices, default=Sport.CRICKET)
    #: `db_default` lets the older code keep writing while a deploy rolls out.
    kind = models.CharField(
        max_length=10, choices=Kind.choices, default=Kind.CLUB, db_default=Kind.CLUB
    )
    #: The organiser whose event it was made for, who can manage it like Qlutch's admins do.
    organiser = models.ForeignKey(
        "organisers.Organiser",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="teams",
    )
    logo = models.ImageField(upload_to="teams/", blank=True)
    home_area = models.CharField(max_length=60, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def slug_source(self) -> str:
        # "Team A" gets made for a match many times a day: a random ending avoids trying
        # -2, -3, -4... until one is free.
        if self.kind == self.Kind.CASUAL:
            return f"{self.name[:40]}-{secrets.token_hex(5)}"
        return self.name


class TeamMembership(TimeStampedModel):
    class Role(models.TextChoices):
        CAPTAIN = "captain", "Captain"
        VICE = "vice", "Vice-captain"
        PLAYER = "player", "Player"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        LEFT = "left", "Left"

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="memberships")
    player = models.ForeignKey(
        "accounts.PlayerProfile", on_delete=models.CASCADE, related_name="memberships"
    )
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.PLAYER)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    joined_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["team", "player"],
                condition=Q(status="active"),
                name="one_active_membership_per_team_player",
            ),
            models.UniqueConstraint(
                fields=["team"],
                condition=Q(status="active", role="captain"),
                name="one_active_captain_per_team",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.player} ({self.get_role_display()}, {self.team})"


def _invite_token() -> str:
    return secrets.token_urlsafe(16)


def _invite_expiry():
    return timezone.now() + timedelta(days=14)


class TeamInvite(TimeStampedModel):
    """A shareable join link: /join/<token>/."""

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="invites")
    token = models.CharField(max_length=32, unique=True, default=_invite_token, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    expires_at = models.DateTimeField(default=_invite_expiry)
    max_uses = models.PositiveIntegerField(default=20)
    uses = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"Invite to {self.team}"

    @property
    def usable(self) -> bool:
        return self.uses < self.max_uses and timezone.now() < self.expires_at
