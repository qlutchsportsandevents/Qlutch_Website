"""What companies tell us before a corporate tournament. A reply is interest, not an entry:
nothing here makes a team or takes a place."""

import uuid

from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel

from . import event


def _names(options: type[models.TextChoices], codes: str) -> list[str]:
    picked = codes.split(",")
    return [name for code, name in options.choices if code in picked]


class CompanyReply(TimeStampedModel):
    class TakingPart(models.TextChoices):
        YES = "yes", "Yes"
        NO = "no", "No"
        MAYBE = "maybe", "Need time to confirm"
        # The first version of the form asked these. Kept for the replies that chose them.
        ONE = "one", "Yes, one team"
        SEVERAL = "several", "Yes, more than one team"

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

    EARLIER_YES = (TakingPart.ONE, TakingPart.SEVERAL)

    # Made when the form is opened, so pressing Send twice changes one reply, not adds another.
    key = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    company = models.CharField(max_length=120)
    team_name = models.CharField(max_length=80, blank=True)
    contact_name = models.CharField("contact person", max_length=80)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    taking_part = models.CharField(max_length=10, choices=TakingPart.choices)
    # Any number of answers each: codes with commas between them, e.g. "saturday,sunday".
    day = models.CharField("preferred days", max_length=60, blank=True)
    surface = models.CharField("pitches", max_length=60, blank=True)
    ground = models.CharField("grounds", max_length=60, blank=True)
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
    def said_yes(self) -> bool:
        return self.taking_part in (self.TakingPart.YES, *self.EARLIER_YES)

    @property
    def day_names(self) -> list[str]:
        return _names(self.Day, self.day)

    @property
    def surface_names(self) -> list[str]:
        return _names(self.Surface, self.surface)

    @property
    def ground_names(self) -> list[str]:
        return _names(self.Ground, self.ground)

    @property
    def whatsapp(self) -> str:
        """For wa.me: only a number we know the country of."""
        return self.phone[1:] if self.phone.startswith("+") else ""
