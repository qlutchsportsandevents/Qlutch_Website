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


@pytest.mark.django_db
def test_service_worker_and_manifest(client):
    """M8: installable. The worker is served from the root so it can control /score/."""
    sw = client.get("/sw.js")
    assert sw.status_code == 200
    assert sw["Content-Type"].startswith("text/javascript")
    assert sw["Cache-Control"] == "no-cache"
    assert 'startsWith("/static/")' in sw.content.decode()

    manifest = client.get("/manifest.webmanifest")
    assert manifest["Content-Type"] == "application/manifest+json"
    data = manifest.json()
    assert data["start_url"] == "/score/"
    assert data["display"] == "standalone"
    assert {i["sizes"] for i in data["icons"]} == {"192x192", "512x512"}
    assert any(i.get("purpose") == "maskable" for i in data["icons"])
    assert 'rel="manifest"' in client.get("/").content.decode()
