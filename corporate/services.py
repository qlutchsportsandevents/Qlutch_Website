"""Saving replies, and adding them up."""

from __future__ import annotations

import uuid
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from core.models import audit

from . import alerts
from .forms import CompanyReplyForm
from .models import CompanyReply

Status, TakingPart = CompanyReply.Status, CompanyReply.TakingPart
#: Far more than we'd ever get. Past it something is filling the form in, so it pauses.
MOST_AN_HOUR = 60


def too_many() -> bool:
    since = timezone.now() - timedelta(hours=1)
    return CompanyReply.objects.filter(created_at__gte=since).count() >= MOST_AN_HOUR


@transaction.atomic
def save_reply(form: CompanyReplyForm, key: uuid.UUID) -> CompanyReply:
    """Save a valid form. The same `key` again (a double tap, or back and Send) updates the
    reply it made. Nothing is thrown away: what looks like spam is set aside, without an email."""
    answers = {name: form.cleaned_data[name] for name in CompanyReplyForm.Meta.fields}
    spam = bool(form.cleaned_data["leave_empty"])
    first = answers | {"status": Status.SET_ASIDE if spam else Status.NEW}
    reply, created = CompanyReply.objects.get_or_create(key=key, defaults=first)
    changed = not created and any(getattr(reply, k) != v for k, v in answers.items())
    if changed:
        for name, value in answers.items():
            setattr(reply, name, value)
        reply.save()
    if (created or changed) and not spam:
        alerts.company_replied(reply, changed=changed)
    return reply


@transaction.atomic
def set_status(reply: CompanyReply, status: str, *, by) -> None:
    if status not in Status.values:
        raise ValueError(status)
    before = reply.status
    if status == before:
        return
    reply.status = status
    reply.save(update_fields=["status", "updated_at"])
    audit(by, "company_reply.status", reply, before={"status": before}, after={"status": status})


def _ranked(options, answers: list[str]) -> list[dict]:
    """Most wanted first. Equal counts share a position. A company may count for several."""
    picked = [a.split(",") for a in answers]
    rows = [{"name": name, "count": sum(code in p for p in picked)} for code, name in options]
    rows.sort(key=lambda r: -r["count"])
    for row in rows:
        row["position"] = 1 + sum(r["count"] > row["count"] for r in rows)
        row["leads"] = row["position"] == 1 and row["count"] > 0
    return rows


def totals(replies: list[CompanyReply]) -> dict:
    """What the companies want, leaving out replies set aside."""
    counted = [r for r in replies if r.status != Status.SET_ASIDE]
    said = {v: sum(r.taking_part == v for r in counted) for v in TakingPart.values}
    days = [r.day for r in counted]

    def can_play(day: str) -> int:
        """The answers overlap: someone happy with either day can play on both."""
        return sum(not {day, "weekend", "any"}.isdisjoint(d.split(",")) for d in days)

    return {
        "replies": len(counted),
        "yes": sum(r.said_yes for r in counted),
        "maybe": said["maybe"],
        "no": said["no"],
        "days": _ranked(CompanyReply.Day.choices, days),
        "saturday": can_play("saturday"),
        "sunday": can_play("sunday"),
        "surfaces": _ranked(CompanyReply.Surface.choices, [r.surface for r in counted]),
        "grounds": _ranked(CompanyReply.Ground.choices, [r.ground for r in counted]),
    }
