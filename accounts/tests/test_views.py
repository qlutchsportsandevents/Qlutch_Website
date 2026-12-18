"""M7: sign-in, the profile page, public player pages, and who can see a phone number."""

from __future__ import annotations

import re
from html import unescape
from urllib.parse import parse_qs, urlsplit

import pytest
from allauth.socialaccount.models import SocialAccount, SocialLogin
from django.test import RequestFactory
from django.urls import reverse

from accounts.adapters import AccountAdapter, SocialAccountAdapter
from accounts.models import PlayerProfile, User
from accounts.services import ensure_profile
from core.models import AuditLog
from core.permissions import can_see_phone
from matches.tests.factories import make_team, make_user
from teams.models import TeamMembership

pytestmark = pytest.mark.django_db


class TestSignIn:
    def test_page_offers_google_when_configured(self, client, settings):
        settings.GOOGLE_CLIENT_ID = ""
        page = client.get(reverse("login")).content.decode()
        assert "isn&#x27;t set up" in page or "set up on this server" in page
        settings.GOOGLE_CLIENT_ID = "web-client.apps.googleusercontent.com"
        page = client.get(reverse("login") + "?next=/me/").content.decode()
        assert "Continue with Google" in page
        assert "/accounts/google/login/?next=%2Fme%2F" in page
        assert "Staff sign-in with a password" in page

    def test_google_sends_them_back_to_exactly_where_they_were(self, client, settings):
        settings.GOOGLE_CLIENT_ID = "web-client.apps.googleusercontent.com"
        page = client.get(reverse("login"), {"next": "/t/cup/spin/?team=22"}).content.decode()
        action = unescape(re.search(r'action="(/accounts/google/[^"]+)"', page)[1])
        assert parse_qs(urlsplit(action).query) == {"next": ["/t/cup/spin/?team=22"]}

    def test_staff_password_still_works(self, client):
        User.objects.create_user("boss@example.com", password="pw-for-tests-only", is_staff=True)
        response = client.post(
            reverse("login"), {"username": "boss@example.com", "password": "pw-for-tests-only"}
        )
        assert response["Location"] == reverse("accounts:me")
        client.logout()
        response = client.post(reverse("login"), {"username": "boss@example.com", "password": "x"})
        assert "That email and password don" in response.content.decode()

    def test_no_local_signup(self, client):
        assert not AccountAdapter().is_open_for_signup(RequestFactory().get("/"))
        page = client.get("/accounts/signup/", follow=True)
        assert "Sign up" not in page.content.decode() or page.status_code != 200

    def test_google_sign_up_makes_a_profile(self):
        user = User(email="ravi@example.com")
        account = SocialAccount(provider="google", uid="g-1", extra_data={"name": "Ravi Kumar"})
        login = SocialLogin(user=user, account=account)
        request = RequestFactory().get("/")
        request.session = {}
        adapter = SocialAccountAdapter()
        assert adapter.is_open_for_signup(request, login)
        saved = adapter.save_user(request, login)
        assert saved.player.display_name == "Ravi Kumar"
        assert not saved.has_usable_password()


class TestProfile:
    def test_first_visit_makes_a_profile_named_from_email(self, client):
        user = make_user("ravi.kumar@example.com")
        client.force_login(user)
        page = client.get(reverse("accounts:me"))
        assert page.status_code == 200
        assert user.player.display_name == "Ravi Kumar"
        assert ensure_profile(user) == user.player  # idempotent
        assert AuditLog.objects.filter(action="create_profile").count() == 1

    def test_edit_and_validate(self, client):
        user = make_user("p@example.com")
        client.force_login(user)
        url = reverse("accounts:me")
        response = client.post(url, {"display_name": "  ", "phone": "call me"})
        assert response.status_code == 200
        form = response.context["form"]
        assert set(form.errors) == {"display_name", "phone"}
        client.post(
            url,
            {
                "display_name": "Ravi  K",
                "phone": "+91 98765 43210",
                "area": "Adyar",
                "playing_role": "ar",
            },
        )
        user.player.refresh_from_db()
        assert (user.player.display_name, user.player.phone) == ("Ravi K", "+91 98765 43210")
        assert AuditLog.objects.filter(action="edit_profile").exists()

    def test_sign_in_needed(self, client):
        response = client.get(reverse("accounts:me"))
        assert reverse("login") in response["Location"]

    def test_captain_sees_matches_to_pick(self, client):
        from matches.tests.factories import make_match

        a = make_team("Avadi", players=2)
        b = make_team("Besant", players=2)
        make_match(a, b)
        client.force_login(a[1][0].user)
        page = client.get(reverse("accounts:me")).content.decode()
        assert "Pick your XI" in page
        assert "Avadi v Besant" in page


@pytest.fixture
def cast():
    """A player in Vipers, with every kind of viewer around them."""
    _, (captain, player, teammate) = make_team("Vipers", players=3)
    player.phone = "+91 90000 00001"
    player.save()
    _, (other_captain, _) = make_team("Titans", players=2)
    return {
        "player": player,
        "self": player.user,
        "captain": captain.user,
        "teammate": teammate.user,
        "other captain": other_captain.user,
        "admin": make_user("boss@example.com", is_staff=True),
        "stranger": make_user("stranger@example.com"),
    }


@pytest.mark.parametrize(
    ("viewer", "sees"),
    [
        ("anonymous", False),
        ("stranger", False),
        ("teammate", False),
        ("other captain", False),
        ("captain", True),
        ("admin", True),
        ("self", True),
    ],
)
def test_phone_visibility_per_role(client, cast, viewer, sees):
    player = cast["player"]
    if viewer != "anonymous":
        client.force_login(cast[viewer])
    page = client.get(reverse("accounts:player", args=[player.slug])).content.decode()
    assert ("90000 00001" in page) is sees
    from django.contrib.auth.models import AnonymousUser

    user = cast.get(viewer, AnonymousUser())
    assert can_see_phone(user, player) is sees


def test_captain_loses_phone_access_when_the_player_leaves(cast):
    player = cast["player"]
    TeamMembership.objects.filter(player=player).update(status=TeamMembership.Status.LEFT)
    assert not can_see_phone(cast["captain"], player)


def test_player_page_shows_career_and_teams(client):
    from matches.tests.factories import Scorer, make_match, start

    a = make_team("Avadi", players=2)
    b = make_team("Besant", players=2)
    match = make_match(a, b)
    sc = Scorer(start(match, a[0]))
    sc.six()
    star = a[1][0]
    page = client.get(reverse("accounts:player", args=[star.slug])).content.decode()
    assert "Avadi" in page
    assert ">6<" in page  # runs
    assert "600.00" in page  # strike rate
    nobody = PlayerProfile.objects.create(display_name="New Guy")
    page = client.get(reverse("accounts:player", args=[nobody.slug])).content.decode()
    assert "No matches scored yet" in page
