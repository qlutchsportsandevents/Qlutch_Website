"""Signing in to the API, and the signed-in user: `/api/v1/auth/…` and `/api/v1/me/`."""

from __future__ import annotations

from typing import Any

from allauth.socialaccount.models import SocialAccount
from django.db import transaction
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.app_sign_in import BadCode, redeem
from accounts.deletion import delete_account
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


def user_json(user) -> dict[str, Any]:
    profile = ensure_profile(user)
    return {"email": user.email, "player": profile.slug, "name": profile.display_name}


def _signed_in(user, how: str) -> dict[str, Any]:
    refresh = RefreshToken.for_user(user)
    audit(user, "api_sign_in", user, note=how)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": user_json(user),
    }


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
        body = _signed_in(user, "google id token")
        body["user"]["new"] = created
        return Response(body, status=201 if created else 200)


class AppCodeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=1024)
    verifier = serializers.CharField(max_length=128)


class AppExchange(APIView):
    """POST {"code", "verifier"} from /app/sign-in/ -> {"access", "refresh", "user"}."""

    authentication_classes = ()
    permission_classes = ()
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth"

    @transaction.atomic
    def post(self, request):
        body = AppCodeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            user = redeem(**body.validated_data)
        except BadCode:
            return Response({"detail": "That sign-in has expired. Try again."}, status=401)
        return Response(_signed_in(user, "app"))


class Me(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        return Response(user_json(request.user))

    def delete(self, request):
        delete_account(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
