"""The company form, and the staff page behind it."""

from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import datetime

import pytest
from django.conf import settings
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from core.models import AuditLog
from corporate import event, services
from corporate.forms import CompanyReplyForm
from corporate.models import CompanyReply
from matches.tests.factories import make_user

pytestmark = pytest.mark.django_db

FORM = "/corporate/"


def answers(**changes) -> dict:
    return {
        "key": str(uuid.uuid4()),
        "company": "Acme Ltd",
        "team_name": "",
        "contact_name": "Priya",
        "phone": "98765 43210",
        "email": "",
        "taking_part": "yes",
        "day": ["saturday", "sunday"],
        "surface": ["turf"],
        "ground": ["sam", "other"],
        "suggestion": "Good umpires",
    } | changes


def reply(**fields) -> CompanyReply:
    base = {"company": "Acme", "contact_name": "Priya", "taking_part": "yes"}
    return CompanyReply.objects.create(**base | fields)


def test_a_company_replies_without_an_account(client, django_capture_on_commit_callbacks):
    assert client.get(FORM).status_code == 200
    with django_capture_on_commit_callbacks(execute=True):
        page = client.post(FORM, answers(email="priya@acme.test"), follow=True)
    assert page.redirect_chain == [(reverse("corporate:thanks"), 302)]
    assert "Thanks, Acme Ltd" in page.content.decode()
    got = CompanyReply.objects.get()
    assert (got.phone, got.status) == ("+919876543210", "new")
    assert (got.day, got.surface, got.ground) == ("saturday,sunday", "turf", "sam,other")
    sent = mail.outbox[0]
    assert sent.to == settings.ALERT_EMAILS
    assert sent.reply_to == ["priya@acme.test"]
    for said in ("Saturday; Sunday", "Turf", "Sam Maidan; I'd prefer", "Good umpires"):
        assert said in sent.body


def test_sending_twice_changes_one_reply(client, django_capture_on_commit_callbacks):
    data = answers()
    with django_capture_on_commit_callbacks(execute=True):
        client.post(FORM, data)
        client.post(FORM, data)
    assert len(mail.outbox) == 1  # nothing changed the second time
    with django_capture_on_commit_callbacks(execute=True):
        client.post(FORM, data | {"taking_part": "maybe"})
    assert CompanyReply.objects.get().taking_part == "maybe"
    assert "changed its answers" in mail.outbox[1].body


def test_no_drops_the_hidden_questions(client):
    client.post(FORM, answers(taking_part="no", ground=["nonsense"]))
    got = CompanyReply.objects.get()
    assert (got.day, got.surface, got.ground) == ("", "", "")
    assert got.suggestion == "Good umpires"


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"company": " "}, "company"),
        ({"contact_name": ""}, "contact_name"),
        ({"phone": "", "email": ""}, "phone"),
        ({"phone": "12345"}, "phone"),
        ({"email": "priya@"}, "email"),
        ({"taking_part": ""}, "taking_part"),
        ({"taking_part": "several"}, "taking_part"),  # no longer offered
        ({"day": ["saturday", "someday"]}, "day"),
        ({"surface": "ice"}, "surface"),
        ({"ground": "nonsense"}, "ground"),
        ({"suggestion": "x" * 1001}, "suggestion"),
    ],
)
def test_what_is_missing_is_pointed_out_and_nothing_is_lost(client, changes, field):
    page = client.post(FORM, answers(**changes))
    assert page.status_code == 200
    assert list(page.context["form"].errors) == [field]
    assert "Good umpires" in page.content.decode() or field == "suggestion"
    assert not CompanyReply.objects.exists()


@pytest.mark.parametrize(
    ("typed", "kept"),
    [
        ("9876543210", "+919876543210"),
        ("09876543210", "+919876543210"),
        ("91 98765-43210", "+919876543210"),
        ("+65 8123 4567", "+6581234567"),
        ("044 2345 6789", "04423456789"),  # a landline: no WhatsApp link
    ],
)
def test_phone_numbers(typed, kept):
    form = CompanyReplyForm(answers(phone=typed))
    assert form.is_valid()
    assert form.cleaned_data["phone"] == kept
    assert CompanyReply(phone=kept).whatsapp == (kept[1:] if kept[0] == "+" else "")


def test_a_bot_is_set_aside_quietly(client, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        client.post(FORM, answers(leave_empty="http://spam.test"))
    assert CompanyReply.objects.get().status == "set_aside"
    assert not mail.outbox


def test_a_flood_pauses_the_form_and_keeps_the_answers(client, monkeypatch):
    monkeypatch.setattr(services, "MOST_AN_HOUR", 1)
    reply()
    page = client.post(FORM, answers()).content.decode()
    assert "take your answers just now" in page
    assert "Acme Ltd" in page
    assert CompanyReply.objects.count() == 1


def test_a_bad_key_still_saves(client):
    client.post(FORM, answers(key="nonsense"))
    assert CompanyReply.objects.count() == 1


def test_thanks_needs_a_reply(client):
    assert client.get(reverse("corporate:thanks")).url == FORM


def test_after_the_date_the_form_stays_open(client, monkeypatch):
    monkeypatch.setattr(event, "REPLY_BY", timezone.localdate().replace(year=2020))
    assert "Send yours anyway" in client.get(FORM).content.decode()
    client.post(FORM, answers())
    assert CompanyReply.objects.get().is_late


def test_late_goes_by_the_day_in_india():
    # 11:30 PM on the 4th, then 12:30 AM on the 5th, in India.
    for hour, minute, late in ((18, 0, False), (19, 0, True)):
        at = datetime(2027, 1, 4, hour, minute, tzinfo=timezone.get_fixed_timezone(0))
        assert CompanyReply(created_at=at).is_late is late


def test_only_qlutch_sees_the_replies(client):
    r = reply()
    pages = [
        (client.get, reverse("corporate:replies")),
        (client.get, reverse("corporate:download")),
        (client.post, reverse("corporate:status", args=[r.pk])),
    ]
    for ask, url in pages:
        assert "/accounts/login/" in ask(url).url
    client.force_login(make_user())
    for ask, url in pages:
        assert ask(url).status_code == 403


def test_only_the_details_and_question_two_must_be_answered(client):
    client.post(FORM, answers(day=[], surface=[], ground=[], suggestion=""))
    assert CompanyReply.objects.count() == 1


def test_totals():
    reply(day="saturday,weekend", surface="turf")
    reply(taking_part="several", day="any", surface="turf,matting")  # from the first version
    reply(taking_part="maybe", day="weekend", surface="mix")
    reply(taking_part="no")
    reply(day="sunday", surface="matting", status="set_aside")
    t = services.totals(list(CompanyReply.objects.all()))
    assert (t["replies"], t["yes"], t["maybe"], t["no"]) == (4, 2, 1, 1)
    assert (t["saturday"], t["sunday"]) == (3, 3)
    assert [(r["name"], r["position"], r["count"]) for r in t["surfaces"]] == [
        ("Turf", 1, 2),
        ("Matting", 2, 1),
        ("A mix of both", 2, 1),
    ]
    assert not any(r["leads"] for r in t["grounds"])  # nobody has picked one


def test_staff_follow_up(client):
    r = reply(phone="+919876543210")
    reply(company="Other Co")
    client.force_login(make_user(is_staff=True))
    page = client.get(reverse("corporate:replies")).content.decode()
    assert "https://wa.me/919876543210" in page
    url = reverse("corporate:status", args=[r.pk])
    client.post(url, {"status": "contacted"})
    client.post(url, {"status": "nonsense"})
    r.refresh_from_db()
    assert r.status == "contacted"
    assert AuditLog.objects.get().after == {"status": "contacted"}
    shown = client.get(reverse("corporate:replies"), {"show": "contacted"}).context["replies"]
    assert shown == [r]


def test_download_is_safe_to_open(client):
    reply(company='=HYPERLINK("http://bad.test")', phone="+919876543210", ground="sam,sumangali")
    client.force_login(make_user(is_staff=True))
    text = client.get(reverse("corporate:download")).content.decode("utf-8-sig")
    row = next(iter(csv.DictReader(io.StringIO(text))))
    assert row["Company"].startswith("'=")
    assert row["Phone"] == "91 9876543210"
    assert row["Ground"] == "Sam Maidan; Sumangali Reddy's"


def test_the_public_site_forwards_the_form():
    rewrites = json.loads((settings.BASE_DIR / "landing/vercel.json").read_text())["rewrites"]
    assert {"/corporate", "/corporate/:path(.*)"} <= {r["source"] for r in rewrites}
