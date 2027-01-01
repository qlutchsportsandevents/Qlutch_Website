"""Signing in to the phone app through the website, and deleting an account."""

from __future__ import annotations

import base64
import hashlib
import uuid
from urllib.parse import parse_qs, urlsplit

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.deletion import FORMER_PLAYER, delete_account
from accounts.models import PlayerProfile, User
from accounts.services import ensure_profile
from core.models import AuditLog
from matches.models import Match
from matches.quick import create_quick_match
from matches.tests.factories import make_match, make_team

pytestmark = pytest.mark.django_db

VERIFIER = "v" * 50
CHALLENGE = (
    base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b"=").decode()
)
PAGE = f"/app/sign-in/?challenge={CHALLENGE}&state=abc"


@pytest.fixture
def asha():
    user = User.objects.create_user("asha@example.test", "pw-for-tests")
    ensure_profile(user, "Asha")
    return user


@pytest.fixture
def signed_in(client, asha):
    client.force_login(asha)
    return client


def code_from(client) -> str:
    sent = client.post(PAGE)
    assert sent.status_code == 302
    url = urlsplit(sent["Location"])
    assert (url.scheme, url.netloc) == ("qlutch", "auth")
    query = parse_qs(url.query)
    assert query["state"] == ["abc"]
    return query["code"][0]


def swap(code, verifier=VERIFIER):
    return APIClient().post(
        "/api/v1/auth/app/", {"code": code, "verifier": verifier}, format="json"
    )


class TestSignIn:
    def test_signs_the_app_in(self, signed_in):
        assert "asha@example.test" in signed_in.get(PAGE).content.decode()
        got = swap(code_from(signed_in))
        assert got.status_code == 200
        assert got.json()["user"]["name"] == "Asha"
        api = APIClient(HTTP_AUTHORIZATION=f"Bearer {got.json()['access']}")
        assert api.get("/api/v1/me/").json()["email"] == "asha@example.test"
        again = APIClient().post("/api/v1/auth/refresh/", {"refresh": got.json()["refresh"]})
        assert set(again.json()) == {"access", "refresh"}

    def test_a_code_works_once(self, signed_in):
        code = code_from(signed_in)
        assert swap(code).status_code == 200
        assert swap(code).status_code == 401

    def test_a_code_is_no_use_to_another_app(self, signed_in):
        code = code_from(signed_in)
        assert swap(code, "w" * 50).status_code == 401
        assert swap(code, "short").status_code == 401
        assert swap("nonsense").status_code == 401

    def test_a_code_expires(self, signed_in, monkeypatch):
        code = code_from(signed_in)
        monkeypatch.setattr("accounts.app_sign_in.MAX_AGE", -1)
        assert swap(code).status_code == 401

    def test_not_for_a_disabled_account(self, signed_in, asha):
        code = code_from(signed_in)
        User.objects.filter(pk=asha.pk).update(is_active=False)
        assert swap(code).status_code == 401

    def test_signs_in_first(self, client):
        sent = client.get(PAGE)
        assert sent["Location"].startswith("/accounts/login/")
        assert "Sign in to the app" in client.get(sent["Location"]).content.decode()

    @pytest.mark.parametrize("query", ["", "?challenge=x&state=abc", f"?challenge={CHALLENGE}"])
    def test_only_from_the_app(self, signed_in, query):
        assert signed_in.get(f"/app/sign-in/{query}").status_code == 400


class TestDelete:
    def test_takes_everything_personal_with_it(self, asha, django_capture_on_commit_callbacks):
        names = {"a": {"name": "Asha"}, "b": {"name": "Ravi"}}
        create_quick_match(asha, {"client_id": str(uuid.uuid4()), "sport": "badminton", **names})
        assert Match.objects.count() == 1
        with django_capture_on_commit_callbacks(execute=True):
            delete_account(asha)
        assert not User.objects.exists()
        assert not PlayerProfile.objects.exists()
        assert not Match.objects.exists()
        entries = AuditLog.objects.values_list("object_repr", "note", "before", "after")
        assert "asha" not in str(list(entries)).lower()

    def test_a_scorecard_keeps_the_score_and_loses_the_name(self, asha):
        match = make_match(make_team("Kings"), make_team("Queens"))
        spot = match.squad.first()
        player = spot.player
        PlayerProfile.objects.filter(user=asha).delete()
        PlayerProfile.objects.filter(pk=player.pk).update(user=asha, phone="999", area="Adyar")
        delete_account(User.objects.get(pk=asha.pk))
        player = PlayerProfile.objects.get(pk=player.pk)
        assert (player.display_name, player.phone, player.area) == (FORMER_PLAYER, "", "")
        assert player.user is None
        assert player.slug.startswith("former-player")
        assert not player.memberships.exists()
        assert match.squad.filter(player=player).exists()

    def test_on_the_web(self, client, asha):
        url = reverse("accounts:delete_account")
        assert "Sign in first" in client.get(url).content.decode()
        client.post(url, {"sure": "yes"})  # signed out: nothing to delete
        client.force_login(asha)
        client.post(url)  # box not ticked
        assert User.objects.filter(pk=asha.pk).exists()
        done = client.post(url, {"sure": "yes"}, follow=True)
        assert "Your account has been deleted." in done.content.decode()
        assert not User.objects.exists()

    def test_in_the_app(self, asha):
        assert APIClient().delete("/api/v1/me/").status_code == 401
        api = APIClient()
        api.force_authenticate(asha)
        assert api.delete("/api/v1/me/").status_code == 204
        assert not User.objects.exists()


@pytest.mark.parametrize("page", ["/privacy/", "/rules/"])
def test_the_small_print_is_public(client, page):
    assert client.get(page).status_code == 200
