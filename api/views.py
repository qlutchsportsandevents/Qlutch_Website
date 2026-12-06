"""API v1, auth only for now: swap a Google ID token for a Qlutch JWT pair.

The rest of `/api/v1/` (tournaments, matches, scoring) follows in a later milestone and
will call the same services as the web pages.
"""

from __future__ import annotations

from allauth.socialaccount.models import SocialAccount
from django.db import transaction
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.services import ensure_profile, find_or_create_google_user
from core.models import audit

from .google import GoogleIdentity, InvalidGoogleToken, verify_id_token


class GoogleTokenSerializer(serializers.Serializer):
    id_token = serializers.CharField(max_length=4096)


@transaction.atomic
def user_for(identity: GoogleIdentity):
    """The Qlutch account for this Google account: by Google id, else by email."""
    link = SocialAccount.objects.filter(provider="google", uid=identity.sub).first()
    if link is not None:
        ensure_profile(link.user, identity.name)
        return link.user, False
    user, created = find_or_create_google_user(email=identity.email, name=identity.name)
    SocialAccount.objects.create(
        user=user, provider="google", uid=identity.sub, extra_data={"email": identity.email}
    )
    return user, created


class GoogleExchange(APIView):
    """POST {"id_token": "..."} -> {"access", "refresh", "user"}."""

    authentication_classes = ()
    permission_classes = ()
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth"

    def post(self, request):
        body = GoogleTokenSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            identity = verify_id_token(body.validated_data["id_token"])
        except InvalidGoogleToken as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_401_UNAUTHORIZED)
        user, created = user_for(identity)
        if not user.is_active:
            return Response({"detail": "This account is disabled."}, status=403)
        refresh = RefreshToken.for_user(user)
        audit(user, "api_sign_in", user, note="google id token")
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": {
                    "email": user.email,
                    "player": user.player.slug,
                    "name": user.player.display_name,
                    "new": created,
                },
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
