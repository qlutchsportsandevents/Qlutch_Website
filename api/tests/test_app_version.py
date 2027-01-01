"""An app that is too old is asked to update; everyone else is left alone."""

import pytest

pytestmark = pytest.mark.django_db


def ask(client, version):
    headers = {"X-Qlutch-App": version} if version else {}
    return client.get("/api/v1/live/", headers=headers)


def test_nobody_is_stopped_until_we_say_so(client):
    assert ask(client, "android/1").status_code == 200


def test_old_apps_are_asked_to_update(client, settings):
    settings.MIN_APP_BUILD = 5
    old = ask(client, "android/4")
    assert (old.status_code, old.json()["code"]) == (426, "update")
    for fine in ("android/5", "android/12", "web/1", "nonsense", None):
        assert ask(client, fine).status_code == 200
    assert client.get("/privacy/", headers={"X-Qlutch-App": "android/4"}).status_code == 200
