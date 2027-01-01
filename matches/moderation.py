"""Reports about quick matches, which anyone can make and share."""

from __future__ import annotations

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

from core.models import audit

from .models import Match, MatchReport

#: Different people who must complain before a match is hidden without waiting for us.
HIDE_AT = 3


@transaction.atomic
def report_match(match: Match, reason: str, *, by=None) -> MatchReport:
    """Store the report and tell Qlutch. Three signed-in people hide the match at once;
    reports without an account never do, so nobody can take a match down alone."""
    report = MatchReport.objects.create(match=match, reason=reason, reported_by=by)
    people = match.reports.filter(handled=False).exclude(reported_by=None)
    if by is not None and people.values("reported_by").distinct().count() >= HIDE_AT:
        hide(match, True, by=None)
    if settings.ALERT_EMAILS and settings.SEND_ALERTS:
        body = f"{match}\nLink code: {match.share_code}\n\n{reason}\n\nReview it in the admin."
        transaction.on_commit(
            lambda: send_mail(
                "Match reported", body, None, settings.ALERT_EMAILS, fail_silently=True
            )
        )
    return report


def hide(match: Match, hidden: bool, *, by) -> None:
    """Take a match down (its link stops working), or put it back."""
    Match.objects.filter(pk=match.pk).update(hidden=hidden)
    audit(by, "hide_match" if hidden else "show_match", match)
