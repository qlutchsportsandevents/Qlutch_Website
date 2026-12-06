"""Verifying a Google ID token (from Sign in with Google on Android, iOS or the web).

The token is a JWT signed by Google. We check the signature against Google's published
keys, the issuer, our client ids as the audience, the expiry, and that Google has verified
the email. Only then is it trusted.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import jwt
from django.conf import settings

JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = ("accounts.google.com", "https://accounts.google.com")


class InvalidGoogleToken(Exception):
    pass


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str
    email: str
    name: str


@lru_cache(maxsize=1)
def jwks_client() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(JWKS_URL, cache_keys=True, lifespan=3600)


def verify_id_token(token: str) -> GoogleIdentity:
    audiences = settings.GOOGLE_ID_TOKEN_AUDIENCES
    if not audiences:
        raise InvalidGoogleToken("Google sign-in isn't set up on this server.")
    try:
        key = jwks_client().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            audience=audiences,
            issuer=ISSUERS,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            leeway=30,
        )
    except (jwt.PyJWTError, jwt.PyJWKClientError) as exc:
        raise InvalidGoogleToken("That Google sign-in token isn't valid.") from exc
    email = claims.get("email", "")
    if not email or claims.get("email_verified") not in (True, "true"):
        raise InvalidGoogleToken("Google hasn't verified this email address.")
    return GoogleIdentity(sub=str(claims["sub"]), email=email.lower(), name=claims.get("name", ""))
