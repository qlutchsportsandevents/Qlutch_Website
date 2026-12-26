"""What companies tell us before a corporate tournament. A reply is interest, not an entry:
nothing here makes a team or takes a place."""

import uuid

from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel

from . import event


class CompanyReply(TimeStampedModel):
    class TakingPart(models.TextChoices):
        ONE = "one", "Yes, one team"
        SEVERAL = "several", "Yes, more than one team"
        MAYBE = "maybe", "Maybe"
        NO = "no", "Not this time"

    class Day(models.TextChoices):
        SATURDAY = "saturday", "Saturday"
        SUNDAY = "sunday", "Sunday"
        WEEKEND = "weekend", "Saturday or Sunday, both are fine"
        ANY = "any", "Any day, weekdays too"

    class Surface(models.TextChoices):
        TURF = "turf", "Turf"
        MATTING = "matting", "Matting"
        MIX = "mix", "A mix of both"

    class Ground(models.TextChoices):
        SAM = "sam", "Sam Maidan"
        SUMANGALI = "sumangali", "Sumangali Reddy's"
        OTHER = "other", "I'd prefer other grounds"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        CONFIRMED = "confirmed", "Confirmed"
        SET_ASIDE = "set_aside", "Set aside"  # a duplicate or spam: left out of the totals

    # Made when the form is opened, so pressing Send twice changes one reply, not adds another.
    key = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    company = models.CharField(max_length=120)
    team_name = models.CharField(max_length=80, blank=True)
    contact_name = models.CharField("contact person", max_length=80)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    taking_part = models.CharField(max_length=10, choices=TakingPart.choices)
    day = models.CharField("preferred day", max_length=10, choices=Day.choices, blank=True)
    surface = models.CharField(max_length=10, choices=Surface.choices, blank=True)
    ground = models.CharField(max_length=10, choices=Ground.choices, blank=True)
    suggestion = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NEW)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name_plural = "company replies"

    def __str__(self) -> str:
        return self.company

    @property
    def is_late(self) -> bool:
        return timezone.localdate(self.created_at) > event.REPLY_BY

    @property
    def whatsapp(self) -> str:
        """For wa.me: only a number we know the country of."""
        return self.phone[1:] if self.phone.startswith("+") else ""
