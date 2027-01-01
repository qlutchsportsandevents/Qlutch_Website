"""Signing in to the phone app through the website.

The app opens /app/sign-in/ in the phone's browser, where the usual Google sign-in works and
the app never sees a password. Afterwards the browser hands the app a code, which it swaps
for its tokens. Another app could claim the `qlutch://` address and catch the code, so the
code only works with a secret the real app kept to itself (PKCE, RFC 7636).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
from typing import ClassVar
from urllib.parse import urlencode

from django.contrib.auth.models import update_last_login
from django.core import signing
from django.http import HttpResponseRedirect

from .models import User

SALT = "qlutch.app-sign-in"
MAX_AGE = 120  # seconds
RETURN_TO = "qlutch://auth"

#: A SHA-256 in URL-safe base64, without padding.
CHALLENGE = re.compile(r"[A-Za-z0-9_-]{43}")
STATE = re.compile(r"[A-Za-z0-9_-]{1,64}")
VERIFIER = re.compile(r"[A-Za-z0-9._~-]{43,128}")


class BadCode(Exception):
    pass


class BackToApp(HttpResponseRedirect):
    allowed_schemes: ClassVar = ["qlutch"]


def _last_login(user: User) -> str:
    return user.last_login.isoformat() if user.last_login else ""


def back_to_app(user: User, challenge: str, state: str) -> BackToApp:
    code = signing.dumps([user.pk, challenge, _last_login(user)], salt=SALT, compress=True)
    return BackToApp(f"{RETURN_TO}?{urlencode({'code': code, 'state': state})}")


def redeem(code: str, verifier: str) -> User:
    """The user a code was made for. Using it changes `last_login`, so it works once."""
    try:
        pk, challenge, last_login = signing.loads(code, salt=SALT, max_age=MAX_AGE)
    except (signing.BadSignature, ValueError, TypeError) as exc:
        raise BadCode from exc
    if not VERIFIER.fullmatch(verifier):
        raise BadCode
    digest = hashlib.sha256(verifier.encode()).digest()
    made = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    user = User.objects.select_for_update().filter(pk=pk, is_active=True).first()
    if user is None or not hmac.compare_digest(made, challenge) or _last_login(user) != last_login:
        raise BadCode
    update_last_login(None, user)
    return user
