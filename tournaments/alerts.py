"""Emails about entries: to Qlutch when a captain takes a place, to the captain when their
team is in and when their group is known. And one to a scorer when they're given a match.

They go out once the change is saved. A mail that can't be sent is logged and forgotten: it
must never cost a captain their place. Without a mail account in the settings none are sent.
"""

from __future__ import annotations

import logging
from functools import partial

from django.conf import settings
from django.core.mail import EmailMessage, get_connection
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from matches.models import Match
from teams.models import TeamMembership

from .models import Registration, Tournament

log = logging.getLogger(__name__)


def _url(name: str, *args) -> str:
    return settings.SITE_URL.rstrip("/") + reverse(name, args=args)


def _captain(reg: Registration):
    """The team's captain, if they have an account to write to."""
    member = (
        reg.team.memberships.filter(
            role=TeamMembership.Role.CAPTAIN, status=TeamMembership.Status.ACTIVE
        )
        .select_related("player__user")
        .first()
    )
    return member.player if member and member.player.user_id else None


def _send(mails: list[EmailMessage]) -> None:
    try:
        get_connection().send_messages(mails)
    except Exception:  # whatever the mail server does, the entry stands
        log.exception("Could not send %d email(s) about entries", len(mails))


def _mail(to: list[str], subject: str, lines: list[str]) -> EmailMessage:
    return EmailMessage(" ".join(subject.split()), "\n\n".join(filter(None, lines)), to=to)


def _later(mails: list[EmailMessage]) -> None:
    if mails and settings.SEND_ALERTS:
        transaction.on_commit(partial(_send, mails), robust=True)


def _public(t: Tournament) -> bool:
    return t.is_public and t.status != Tournament.Status.DRAFT


def _fee(reg: Registration) -> str:
    t = reg.tournament
    if not t.entry_fee or reg.payment_status != Registration.Payment.UNPAID:
        return ""
    return (
        f"Your entry fee is ₹{t.entry_fee:,.0f}. "
        f"To pay it, message {t.run_by}: https://wa.me/{t.whatsapp}"
    )


def _contact(captain, t: Tournament) -> list[str]:
    """How to reach a captain. Phone numbers stay between Qlutch and the captain's own team
    (core.permissions.can_see_phone), so an outside organiser gets the email address."""
    phone = [] if t.organiser_id else [captain.phone]
    return [captain.display_name, captain.user.email, *phone]


def team_entered(reg: Registration) -> None:
    """Tell whoever runs the tournament that a captain has taken a place."""
    t, captain = reg.tournament, _captain(reg)
    to = [t.organiser.email] if t.organiser else settings.ALERT_EMAILS
    if not to:
        return
    taken = t.registrations.filter(status=Registration.Status.APPROVED).count()
    who = ", ".join(filter(None, _contact(captain, t)) if captain else [])
    lines = [
        f"{reg.team.name} has entered {t.name}.",
        f"Captain: {who}" if who else "",
        f"{taken} of {t.max_teams} places taken." if t.max_teams else f"{taken} teams in.",
        f"Entry fee: ₹{t.entry_fee:,.0f}, not paid yet." if t.entry_fee else "",
        f"Mark it paid, or withdraw the team: {_url('staff:teams', t.slug)}",
    ]
    _later([_mail(to, f"New team: {reg.team.name} ({t.name})", lines)])


def team_confirmed(reg: Registration, *, by) -> None:
    """Tell the captain their team is in. Not when they are about to spin for their group:
    the mail with the group says it all."""
    t, captain = reg.tournament, _captain(reg)
    if captain is None or not _public(t) or (t.uses_spin and captain.user == by):
        return
    lines = [
        f"{reg.team.name} is in {t.name}.",
        "Spin to find out if you start in Group A or Group B." if t.uses_spin else "",
        _fee(reg),
        f"Your next step: {_url('captain')}",
    ]
    _later([_mail([captain.user.email], f"{reg.team.name} is in {t.name}", lines)])


def group_known(regs: list[Registration]) -> None:
    """Tell each captain which group their team starts in."""
    mails = []
    for reg in regs:
        t, captain = reg.tournament, _captain(reg)
        if captain is None or not _public(t):
            continue
        lines = [
            f"{reg.team.name} starts in Group {reg.drawn_group} of {t.name}.",
            f"The groups and fixtures: {_url('tournaments:overview', t.slug)}",
            f"Add or change your players any time: {_url('teams:manage', reg.team.slug)}",
            _fee(reg),
        ]
        subject = f"{reg.team.name}: Group {reg.drawn_group} in {t.name}"
        mails.append(_mail([captain.user.email], subject, lines))
    _later(mails)


def scorer_added(user, tournament: Tournament | None, match: Match | None = None, *, by) -> None:
    """Tell someone they've been asked to score: one match, or a whole tournament."""
    if user == by:
        return
    what = f"{match.team_a or 'TBD'} v {match.team_b or 'TBD'}" if match else tournament.name
    where = f" in {tournament.name}" if match and tournament else ""
    when = timezone.localtime(match.scheduled_at) if match and match.scheduled_at else None
    lines = [
        f"You've been asked to score {what}{where}.",
        f"It starts {when:%A %-d %B} at {when:%-I:%M %p}." if when else "",
        f"Your matches: {_url('scorer:matches')}",
        f"Can't make it? Tell {tournament.run_by}." if tournament else "",
    ]
    _later([_mail([user.email], f"You're scoring {what}", lines)])
