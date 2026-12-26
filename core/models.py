"""Shared building blocks: the sport seam, timestamps and the audit log."""

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils.text import slugify


class Sport(models.TextChoices):
    """Carried by Tournament, Team and Match. Cricket is scored ball by ball by `scoring/`;
    the others by the engines in `sports/` (see `matches/sport_io.py`)."""

    CRICKET = "cricket", "Cricket"
    BADMINTON = "badminton", "Badminton"
    PICKLEBALL = "pickleball", "Pickleball"
    VOLLEYBALL = "volleyball", "Volleyball"
    FOOTBALL = "football", "Football"


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SluggedModel(TimeStampedModel):
    """Fills `slug` from `slug_source()` on first save, adding -2, -3... if it is taken."""

    slug = models.SlugField(max_length=80, unique=True, blank=True)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(type(self), self.slug_source())
        super().save(*args, **kwargs)

    def slug_source(self) -> str:
        raise NotImplementedError


def unique_slug(model: type[models.Model], value: str, max_length: int = 80) -> str:
    base = slugify(value)[: max_length - 6] or "item"
    slug, n = base, 2
    while model._default_manager.filter(slug=slug).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


class AuditLog(models.Model):
    """Who changed what, with before/after snapshots. Staff actions write here; ball
    edits also get a dedicated `matches.BallEditLog`."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    action = models.CharField(max_length=64)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.CharField(max_length=64)
    target = GenericForeignKey("content_type", "object_id")
    object_repr = models.CharField(max_length=200)
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["content_type", "object_id"])]

    def __str__(self) -> str:
        return f"{self.action} {self.object_repr}"


def audit(actor, action: str, obj: models.Model, *, before=None, after=None, note="") -> AuditLog:
    return AuditLog.objects.create(
        actor=actor,
        action=action,
        content_type=ContentType.objects.get_for_model(obj),
        object_id=str(obj.pk),
        object_repr=str(obj)[:200],
        before=before,
        after=after,
        note=note,
    )
