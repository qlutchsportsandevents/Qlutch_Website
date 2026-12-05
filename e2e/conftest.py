"""Browser tests (Playwright) against a live Django server.

Run with `uv run pytest e2e` after `uv run python manage.py tailwind build`.
"""

import os

import pytest
from django.test import Client

# Playwright's sync API runs an event loop in this thread; Django's ORM must still be
# allowed to run here (it is the test process, not a request handler).
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

PHONE = {"width": 375, "height": 812}


@pytest.fixture
def browser_context_args(browser_context_args):
    return browser_context_args | {
        "viewport": PHONE,
        "is_mobile": True,
        "has_touch": True,
        "device_scale_factor": 2,
    }


@pytest.fixture
def signed_in(context, live_server):
    """Sign a user in by giving the browser a real Django session cookie."""

    def sign_in(user):
        client = Client()
        client.force_login(user)
        context.add_cookies(
            [
                {
                    "name": "sessionid",
                    "value": client.cookies["sessionid"].value,
                    "url": live_server.url,
                }
            ]
        )

    return sign_in
