"""Users sign in with Google, so the email is the identifier. A PlayerProfile is the
cricketer; its `user` is empty for imported players and names a captain typed in, until
someone claims them (teams.services.join_team)."""

import secrets

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models

from core.models import SluggedModel


class UserManager(DjangoUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("users need an email address")
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = None
    email = models.EmailField("email address", unique=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()

    def __str__(self) -> str:
        return self.email


class PlayingRole(models.TextChoices):
    BATTER = "bat", "Batter"
    BOWLER = "bowl", "Bowler"
    ALL_ROUNDER = "ar", "All-rounder"
    KEEPER = "wk", "Wicketkeeper"


class Hand(models.TextChoices):
    RIGHT = "right", "Right"
    LEFT = "left", "Left"


class PlayerProfile(SluggedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="player",
        help_text="Required to be picked in a playing XI. Empty only for Phase 2 imports.",
    )
    display_name = models.CharField(max_length=60)
    phone = models.CharField(
        max_length=20, blank=True, help_text="Private: only admins and the player's captain."
    )
    photo = models.ImageField(upload_to="players/", blank=True)
    playing_role = models.CharField(max_length=4, choices=PlayingRole.choices, blank=True)
    batting_hand = models.CharField(max_length=5, choices=Hand.choices, blank=True)
    bowling_style = models.CharField(max_length=40, blank=True)
    area = models.CharField(max_length=60, blank=True, help_text="Locality in Chennai")
    #: A name typed in for one quick match: no public page, and deleted with the match.
    casual = models.BooleanField(default=False, db_default=False, editable=False)
    looking_for_team = models.BooleanField(default=False)

    class Meta:
        ordering = ["display_name"]

    def __str__(self) -> str:
        return self.display_name

    def slug_source(self) -> str:
        return f"guest-{secrets.token_hex(6)}" if self.casual else self.display_name
