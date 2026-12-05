from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import PlayerProfile
from teams.models import Team, TeamInvite, TeamMembership

pytestmark = pytest.mark.django_db


@pytest.fixture
def team():
    return Team.objects.create(name="Velachery Vipers")


def test_one_active_captain(team):
    a = PlayerProfile.objects.create(display_name="A")
    b = PlayerProfile.objects.create(display_name="B")
    TeamMembership.objects.create(team=team, player=a, role="captain")
    with pytest.raises(IntegrityError), transaction.atomic():
        TeamMembership.objects.create(team=team, player=b, role="captain")
    # A former captain who left does not block a new one.
    TeamMembership.objects.filter(player=a).update(status="left")
    TeamMembership.objects.create(team=team, player=b, role="captain")


def test_one_active_membership_per_player(team):
    a = PlayerProfile.objects.create(display_name="A")
    TeamMembership.objects.create(team=team, player=a, status="left")
    TeamMembership.objects.create(team=team, player=a)
    with pytest.raises(IntegrityError):
        TeamMembership.objects.create(team=team, player=a)


def test_invite_token_and_usability(team):
    invite = TeamInvite.objects.create(team=team)
    assert len(invite.token) >= 20
    assert invite.usable
    invite.uses = invite.max_uses
    assert not invite.usable
    invite.uses = 0
    invite.expires_at = timezone.now() - timedelta(seconds=1)
    assert not invite.usable
    assert str(invite) == "Invite to Velachery Vipers"
