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
    assert 'rel="manifest"' in client.get(reverse("core:home")).content.decode()


@pytest.mark.django_db
class TestHomeAsLandingPage:
    def make(self):
        from matches.tests.factories import make_group, make_team, make_tournament
        from stats.models import TeamStanding
        from tournaments.models import Tournament

        a, _ = make_team("Avadi Aces", 3)
        open_cup = make_tournament("Summer Cup")
        open_cup.status = Tournament.Status.REGISTRATION
        open_cup.save()
        done = make_tournament("Spring Cup")
        done.status = Tournament.Status.COMPLETED
        done.save()
        TeamStanding.objects.create(group=make_group(done, [a]), team=a, position=1)
        return open_cup

    def test_with_nothing_live_it_says_so_and_offers_entry(self, client):
        open_cup = self.make()
        html = client.get(reverse("core:home")).content.decode()
        assert "No match live right now." in html
        assert reverse("tournaments:register", args=[open_cup.slug]) in html
        assert "Won Spring Cup" in html

    def test_with_a_match_live_the_score_leads(self, client):
        from matches.tests.factories import make_match, make_team, start

        self.make()
        a, b = make_team("Besant Blasters", 3), make_team("Chetpet Chargers", 3)
        start(make_match(a, b), a[0])
        html = client.get(reverse("core:home")).content.decode()
        assert ">Live timing</h1>" in html
        assert "No match live right now." not in html


def test_live_page_lives_at_live(client):
    assert reverse("core:home") == "/live/"


def test_root_sends_people_to_the_landing_page(client, settings):
    settings.LANDING_URL = "https://qlutch.example"
    assert client.get("/")["Location"] == "https://qlutch.example"
    settings.LANDING_URL = "/"
    assert client.get("/")["Location"] == "/live/"


@pytest.mark.django_db
def test_pages_name_one_address_for_search_engines(client):
    """The same page answers on several hostnames; each must point at the public one."""
    html = client.get(reverse("core:home"), {"utm_source": "x"}).content.decode()
    assert '<link rel="canonical" href="https://qlutch.test/live/">' in html
    assert html.count('<meta name="description"') == 1


@pytest.mark.django_db
def test_company_form_has_one_description(client):
    html = client.get(reverse("corporate:form")).content.decode()
    assert '<link rel="canonical" href="https://qlutch.test/corporate/">' in html
    assert html.count('<meta name="description"') == 1
