"""Emails about entries: who hears what, and that a broken mail server costs nobody a place."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from django.urls import reverse

from matches.tests.factories import make_team, make_user
from tournaments import services
from tournaments.models import Registration, Tournament

from .test_journey import S, enter, open_cup

pytestmark = pytest.mark.django_db


@pytest.fixture
def cup():
    return open_cup()


@pytest.fixture
def team():
    team, squad = make_team("Chargers", players=3)
    team.captain = squad[0].user
    return team


@pytest.fixture
def sent(mailoutbox, django_capture_on_commit_callbacks):
    """Run something, then return the mails it sent as {address: mail}."""

    def run(fn, *args, **kwargs):
        mailoutbox.clear()
        with django_capture_on_commit_callbacks(execute=True):
            fn(*args, **kwargs)
        return {m.to[0]: m for m in mailoutbox}

    return run


def test_naming_a_team_tells_qlutch_and_spinning_tells_the_captain(client, cup, sent):
    client.force_login(make_user("new@example.com"))
    url = reverse("tournaments:register", args=[cup.slug])
    mails = sent(client.post, url, {"name": "Newcomers"})
    assert list(mails) == ["staff@qlutch.test"]
    mail = mails["staff@qlutch.test"]
    assert mail.subject == "New team: Newcomers (Chennai Cup)"
    assert "new@example.com" in mail.body
    assert "1 of 8 places taken" in mail.body
    assert "₹2,600, not paid yet" in mail.body
    assert f"https://qlutch.test/staff/t/{cup.slug}/teams/" in mail.body
    assert sent(client.post, url, {"name": "Newcomers"}) == {}  # a double tap

    reg = Registration.objects.get()
    spin = reverse("tournaments:spin", args=[cup.slug])
    mails = sent(client.post, spin, {"team": reg.team_id})
    reg.refresh_from_db()
    assert list(mails) == ["new@example.com"]
    mail = mails["new@example.com"]
    assert mail.subject == f"Newcomers: Group {reg.drawn_group} in Chennai Cup"
    assert "Your entry fee is ₹2,600" in mail.body
    assert sent(client.post, spin, {"team": reg.team_id}) == {}  # the same group again


def test_staff_approve_or_move_a_team(cup, team, sent):
    boss = make_user("boss@example.com", is_staff=True)
    reg = enter(cup, team)
    mails = sent(services.set_registration_status, reg, S.APPROVED, by=boss)
    assert list(mails) == [team.captain.email]
    assert "Spin to find out" in mails[team.captain.email].body
    assert sent(services.set_registration_status, reg, S.APPROVED, by=boss) == {}
    mails = sent(services.move_group, reg, "B", by=boss)
    assert "Group B" in mails[team.captain.email].subject
    assert sent(services.set_registration_status, reg, S.WITHDRAWN, by=boss) == {}


def test_no_spin_so_the_captain_hears_at_once(cup, team, sent):
    Tournament.objects.update(format=Tournament.Format.ROUND_ROBIN)
    mails = sent(services.captain_register, cup, team, by=team.captain)
    assert set(mails) == {"staff@qlutch.test", team.captain.email}
    assert mails[team.captain.email].subject == "Chargers is in Chennai Cup"


def test_fixtures_tell_the_captains_who_never_spun(cup, sent):
    boss = make_user("boss@example.com", is_staff=True)
    teams = [make_team(f"T{i}", players=1) for i in range(4)]
    for team, _ in teams:
        enter(cup, team, S.APPROVED)
    first = Registration.objects.first()
    services.spin_group(first, by=boss)
    mails = sent(services.generate_fixtures, cup, services.FixturePlan(qualifiers=2), by=boss)
    assert set(mails) == {squad[0].user.email for _, squad in teams[1:]}


def test_nothing_about_a_draft_or_to_a_team_without_an_account(cup, team, sent):
    boss = make_user("boss@example.com", is_staff=True)
    Tournament.objects.update(status=Tournament.Status.DRAFT)
    assert sent(services.set_registration_status, enter(cup, team), S.APPROVED, by=boss) == {}
    Tournament.objects.update(status=Tournament.Status.REGISTRATION)
    assert sent(services.create_team_for, cup, "Nobody Yet", "", by=boss) == {}


def test_paid_captains_are_not_asked_to_pay(cup, team, sent):
    reg = enter(cup, team, S.APPROVED, payment_status=Registration.Payment.PAID)
    mails = sent(services.spin_group, reg, by=team.captain)
    assert "fee" not in mails[team.captain.email].body


@pytest.mark.parametrize("off", [{"SEND_ALERTS": False}, {"ALERT_EMAILS": []}])
def test_can_be_off(settings, cup, team, sent, off):
    for key, value in off.items():
        setattr(settings, key, value)
    assert sent(services.captain_register, cup, team, by=team.captain) == {}


def test_a_broken_mail_server_costs_nobody_a_place(client, cup, team, sent, settings, caplog):
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST, settings.EMAIL_PORT = "127.0.0.1", 1  # nobody listens there
    client.force_login(team.captain)
    url = reverse("tournaments:register", args=[cup.slug])
    assert sent(client.post, url, {"team": team.pk}) == {}
    assert Registration.objects.get().status == S.APPROVED
    assert "Could not send 1 email" in caplog.text


def test_a_scorer_hears_once_what_they_are_scoring(cup, sent):
    staff, scorer = make_user("boss@example.com"), make_user("scorer@example.com")
    a, b = make_team("Kings"), make_team("Queens")
    match = cup.matches.create(
        team_a=a[0], team_b=b[0], scheduled_at=datetime(2027, 2, 14, 13, 0, tzinfo=UTC)
    )
    mail = sent(services.assign_scorer, match, scorer.email, by=staff)[scorer.email]
    assert mail.subject == "You're scoring Kings v Queens"
    assert "score Kings v Queens in Chennai Cup." in mail.body
    assert "Sunday 14 February at 6:30 PM" in mail.body  # Chennai's clock, not the server's
    assert "https://qlutch.test/score/" in mail.body
    assert sent(services.assign_scorer, match, scorer.email, by=staff) == {}  # again

    mail = sent(services.assign_tournament_scorer, cup, scorer.email, by=staff)[scorer.email]
    assert mail.subject == "You're scoring Chennai Cup"
    assert sent(services.assign_tournament_scorer, cup, staff.email, by=staff) == {}  # yourself
