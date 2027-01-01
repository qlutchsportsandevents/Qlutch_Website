"""An email to Qlutch when a company replies. Sent the way entry emails are: once the reply is
saved, and never at the cost of losing it."""

from __future__ import annotations

from django.conf import settings

from tournaments.alerts import _later, _mail, _url

from .models import CompanyReply


def company_replied(reply: CompanyReply, *, changed: bool) -> None:
    if not settings.ALERT_EMAILS:
        return
    answers = [
        ("Taking part", reply.get_taking_part_display()),
        ("Contact", ", ".join(filter(None, [reply.contact_name, reply.phone, reply.email]))),
        ("Team name", reply.team_name),
        ("Preferred day", "; ".join(reply.day_names)),
        ("Pitch", "; ".join(reply.surface_names)),
        ("Ground", "; ".join(reply.ground_names)),
        ("Suggestions", reply.suggestion),
    ]
    lines = [
        f"{reply.company} has {'changed its answers' if changed else 'replied'}.",
        "\n".join(f"{name}: {value}" for name, value in answers if value),
        f"All replies: {_url('corporate:replies')}",
    ]
    said = reply.get_taking_part_display()
    mail = _mail(settings.ALERT_EMAILS, f"{reply.company}: {said}", lines)
    if reply.email:
        mail.reply_to = [reply.email]
    _later([mail])
