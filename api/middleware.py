"""Telling an old version of the app to update.

Phones keep old versions for months. The app says which one it is (`X-Qlutch-App: android/7`,
its versionCode) on every request, so if one ever has to be stopped, raise `MIN_APP_BUILD`
and it asks its user to update. Matches stay safe on the phone and go up after the update.
"""

from __future__ import annotations

import re

from django.conf import settings
from django.http import JsonResponse

VERSION = re.compile(r"android/(\d{1,9})")


def app_version(get_response):
    def middleware(request):
        if settings.MIN_APP_BUILD and request.path.startswith("/api/"):
            app = VERSION.fullmatch(request.headers.get("X-Qlutch-App", ""))
            if app and int(app[1]) < settings.MIN_APP_BUILD:
                detail = "This version of the app is too old. Update Qlutch to carry on online."
                return JsonResponse({"code": "update", "detail": detail}, status=426)
        return get_response(request)

    return middleware
