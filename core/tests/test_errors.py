"""What people see, and what we hear, when something goes wrong."""

import logging
import sys

import pytest
from django.core import mail
from django.template.loader import render_to_string

from core.error_mail import MailErrors
from matches.tests.factories import make_user

pytestmark = pytest.mark.django_db


def test_a_dead_link_says_so(client):
    response = client.get("/x/notamatch/")
    assert response.status_code == 404
    assert "Nothing here" in response.content.decode()


def test_the_wrong_account_is_told_which_it_is(client):
    user = make_user("someone@example.com")
    client.force_login(user)
    response = client.get("/staff/organisers/")
    assert response.status_code == 403
    page = response.content.decode()
    assert "Not for this account" in page
    assert user.email in page


def test_the_failure_page_needs_nothing(django_assert_num_queries):
    with django_assert_num_queries(0):
        assert "Something broke" in render_to_string("500.html")


def fail(handler, error):
    try:
        raise error
    except type(error):
        record = logging.LogRecord(
            "django.request", logging.ERROR, __file__, 1, "Broke: /x/", (), sys.exc_info()
        )
    handler.handle(record)


def test_failures_are_mailed_once(settings):
    handler = MailErrors()
    for _ in range(3):
        fail(handler, ValueError("nope"))
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == settings.ALERT_EMAILS
    assert "ValueError: nope" in mail.outbox[0].body
    fail(handler, KeyError("other"))
    assert len(mail.outbox) == 2


def test_nothing_is_mailed_without_an_address(settings):
    settings.SEND_ALERTS = False
    fail(MailErrors(), ValueError("nope"))
    assert mail.outbox == []


def test_null_bytes_are_refused(client):
    client.force_login(make_user())
    assert client.get("/x/%00/").status_code == 400
    assert client.get("/live/?q=%00").status_code == 400
    assert client.post("/me/", {"display_name": "a\x00b"}).status_code == 400
