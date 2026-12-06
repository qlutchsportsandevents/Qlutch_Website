"""The JWT exchange: a Google ID token in, a Qlutch access/refresh pair out.

The tokens here are real RS256 JWTs signed by a key made for the test; only the step
that fetches Google's public keys is replaced, so the signature, audience, issuer,
expiry and email checks all run for real.
"""

from __future__ import annotations

import time

import jwt
import pytest
from allauth.socialaccount.models import SocialAccount
from cryptography.hazmat.primitives.asymmetric import rsa
from django.urls import reverse
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import User
from api import google

pytestmark = pytest.mark.django_db

CLIENT_ID = "android-client.apps.googleusercontent.com"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FakeJwks:
    def get_signing_key_from_jwt(self, token):
        return type("SigningKey", (), {"key": KEY.public_key()})()


@pytest.fixture(autouse=True)
def google_keys(monkeypatch, settings):
    settings.GOOGLE_ID_TOKEN_AUDIENCES = [CLIENT_ID]
    monkeypatch.setattr(google, "jwks_client", FakeJwks)


def id_token(key=KEY, **overrides):
    now = int(time.time())
    claims = {
        "iss": "https://accounts.google.com",
        "aud": CLIENT_ID,
        "sub": "1234567890",
        "email": "Ravi@Example.com",
        "email_verified": True,
        "name": "Ravi Kumar",
        "iat": now,
        "exp": now + 600,
    } | overrides
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test"})


def exchange(client, token):
    return client.post(
        reverse("api:auth_google"), {"id_token": token}, content_type="application/json"
    )


def test_new_player_gets_an_account_a_profile_and_tokens(client):
    response = exchange(client, id_token())
    assert response.status_code == 201
    body = response.json()
    user = User.objects.get(email="ravi@example.com")
    assert body["user"] == {
        "email": "ravi@example.com",
        "player": user.player.slug,
        "name": "Ravi Kumar",
        "new": True,
    }
    assert int(AccessToken(body["access"])["user_id"]) == user.pk
    assert not user.has_usable_password()
    assert SocialAccount.objects.get(provider="google", uid="1234567890").user == user

    again = exchange(client, id_token(email="changed@example.com"))  # same Google account
    assert again.status_code == 200
    assert again.json()["user"]["email"] == "ravi@example.com"

    refreshed = client.post(
        reverse("api:auth_refresh"), {"refresh": body["refresh"]}, content_type="application/json"
    )
    assert refreshed.status_code == 200
    assert "access" in refreshed.json()


def test_existing_account_is_linked_by_email(client):
    from matches.tests.factories import make_player

    player = make_player("Ravi")
    player.user.email = "ravi@example.com"
    player.user.save()
    response = exchange(client, id_token())
    assert response.status_code == 200
    assert response.json()["user"]["player"] == player.slug


@pytest.mark.parametrize(
    "bad",
    [
        {"aud": "someone-elses-app"},
        {"iss": "https://evil.example.com"},
        {"exp": int(time.time()) - 3600},
        {"email_verified": False},
        {"email": ""},
    ],
)
def test_bad_tokens_are_refused(client, bad):
    response = exchange(client, id_token(**bad))
    assert response.status_code == 401
    assert not User.objects.exists()


def test_wrong_signature_and_garbage(client):
    assert exchange(client, id_token(key=OTHER_KEY)).status_code == 401
    assert exchange(client, "not-a-jwt").status_code == 401
    assert exchange(client, "").status_code == 400


def test_not_configured(client, settings):
    settings.GOOGLE_ID_TOKEN_AUDIENCES = []
    response = exchange(client, id_token())
    assert response.status_code == 401
    assert "isn't set up" in response.json()["detail"]


def test_disabled_account(client):
    User.objects.create_user("ravi@example.com", is_active=False)
    assert exchange(client, id_token()).status_code == 403


def test_real_jwks_client_points_at_google():
    google.jwks_client.cache_clear() if hasattr(google.jwks_client, "cache_clear") else None
    from api.google import JWKS_URL

    assert JWKS_URL == "https://www.googleapis.com/oauth2/v3/certs"
