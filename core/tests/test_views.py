from unittest import mock

import pytest
from django.db import DatabaseError
from django.urls import reverse


@pytest.mark.django_db
def test_healthz_ok(client):
    response = client.get(reverse("core:healthz"))
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
    assert "no-cache" in response["Cache-Control"]


@pytest.mark.django_db
def test_healthz_reports_database_failure(client):
    with mock.patch("core.views.connection.cursor", side_effect=DatabaseError):
        response = client.get(reverse("core:healthz"))
    assert response.status_code == 503
    assert response.json()["database"] == "unreachable"


@pytest.mark.django_db
def test_home_renders(client):
    response = client.get(reverse("core:home"))
    assert response.status_code == 200
    assert b"Qlutch" in response.content


def test_healthz_rejects_post(client):
    assert client.post(reverse("core:healthz")).status_code == 405
