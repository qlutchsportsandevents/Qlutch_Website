import pytest

from accounts.models import PlayerProfile, User

pytestmark = pytest.mark.django_db


def test_email_is_the_login():
    user = User.objects.create_user("Ravi@Example.com", password="x")
    assert user.email == "Ravi@example.com"
    assert user.check_password("x")
    assert not user.is_staff
    assert str(user) == "Ravi@example.com"


def test_superuser():
    admin = User.objects.create_superuser("admin@example.com", "x")
    assert admin.is_staff
    assert admin.is_superuser


def test_email_required():
    with pytest.raises(ValueError, match="email"):
        User.objects.create_user("")


def test_profile_slug_and_optional_user():
    p = PlayerProfile.objects.create(display_name="Aaditya K")
    assert p.slug == "aaditya-k"
    assert p.user is None
    assert str(p) == "Aaditya K"
