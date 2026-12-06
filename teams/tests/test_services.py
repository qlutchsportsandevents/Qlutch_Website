"""M7: creating teams, invite links, joining, captaincy and leaving."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from core.models import AuditLog
from matches.tests.factories import make_user
from teams import services as ts
from teams.models import TeamInvite, TeamMembership

pytestmark = pytest.mark.django_db

Role = TeamMembership.Role


@pytest.fixture
def captain():
    return make_user("cap@example.com")


@pytest.fixture
def team(captain):
    return ts.create_team(captain, "  Velachery   Vipers ", "Velachery")


def members(team):
    return {(m.player.user.email, m.role) for m in ts.active_members(team)}


def test_creator_is_captain(team, captain):
    assert team.name == "Velachery Vipers"
    assert members(team) == {("cap@example.com", Role.CAPTAIN)}
    assert team.created_by == captain
    with pytest.raises(ts.TeamServiceError) as e:
        ts.create_team(captain, "velachery vipers")
    assert e.value.code == ts.BAD_NAME
    with pytest.raises(ts.TeamServiceError):
        ts.create_team(captain, "   ")


def test_invite_join_and_whatsapp(team, captain):
    invite = ts.new_invite(team, by=captain)
    assert ts.current_invite(team) == invite
    url = ts.whatsapp_url(invite, "https://qlutch.in/join/abc/")
    assert url.startswith("https://wa.me/?text=Join%20Velachery%20Vipers")
    assert "https%3A%2F%2Fqlutch.in%2Fjoin%2Fabc%2F" in url

    ravi = make_user("ravi@example.com")
    ts.join_team(invite, ravi)
    assert ("ravi@example.com", Role.PLAYER) in members(team)
    invite.refresh_from_db()
    assert invite.uses == 1
    with pytest.raises(ts.TeamServiceError) as e:
        ts.join_team(invite, ravi)
    assert e.value.code == ts.ALREADY_MEMBER


def test_new_link_kills_the_old_one(team, captain):
    old = ts.new_invite(team, by=captain)
    new = ts.new_invite(team, by=captain)
    old.refresh_from_db()
    assert not old.usable
    assert ts.current_invite(team) == new
    with pytest.raises(ts.TeamServiceError) as e:
        ts.join_team(old, make_user())
    assert e.value.code == ts.INVITE_USED_UP


def test_used_up_and_expired_links(team, captain):
    invite = ts.new_invite(team, by=captain)
    TeamInvite.objects.filter(pk=invite.pk).update(uses=invite.max_uses)
    with pytest.raises(ts.TeamServiceError):
        ts.join_team(invite, make_user())
    TeamInvite.objects.filter(pk=invite.pk).update(
        uses=0, expires_at=timezone.now() - timedelta(minutes=1)
    )
    with pytest.raises(ts.TeamServiceError):
        ts.join_team(invite, make_user())
    assert ts.current_invite(team) is None


def test_captain_transfer_keeps_one_captain(team, captain):
    invite = ts.new_invite(team, by=captain)
    ravi = make_user("ravi@example.com")
    ts.join_team(invite, ravi)
    ts.transfer_captaincy(team, ravi.player, by=captain)
    assert members(team) == {
        ("ravi@example.com", Role.CAPTAIN),
        ("cap@example.com", Role.VICE),
    }
    ts.transfer_captaincy(team, ravi.player, by=ravi)  # already captain: no change
    assert AuditLog.objects.filter(action="transfer_captaincy").count() == 1

    outsider = make_user("x@example.com")
    from accounts.services import ensure_profile

    with pytest.raises(ts.TeamServiceError) as e:
        ts.transfer_captaincy(team, ensure_profile(outsider), by=ravi)
    assert e.value.code == ts.NOT_A_MEMBER


def test_roles_and_leaving(team, captain):
    invite = ts.new_invite(team, by=captain)
    ravi = make_user("ravi@example.com")
    ts.join_team(invite, ravi)
    ts.set_role(team, ravi.player, Role.VICE, by=captain)
    assert ("ravi@example.com", Role.VICE) in members(team)
    with pytest.raises(ValueError, match="captain"):
        ts.set_role(team, ravi.player, Role.CAPTAIN, by=captain)
    with pytest.raises(ts.TeamServiceError) as e:
        ts.set_role(team, captain.player, Role.PLAYER, by=captain)
    assert e.value.code == ts.CAPTAIN_MUST_HAND_OVER
    with pytest.raises(ts.TeamServiceError):
        ts.remove_member(team, captain.player, by=captain)

    ts.remove_member(team, ravi.player, by=ravi)  # leaves
    assert members(team) == {("cap@example.com", Role.CAPTAIN)}
    assert AuditLog.objects.filter(action="leave_team").exists()
    ts.join_team(invite, ravi)  # can come back
    ts.remove_member(team, ravi.player, by=captain)
    assert AuditLog.objects.filter(action="remove_member").exists()


def test_update_team(team, captain):
    other = ts.create_team(captain, "Titans")
    with pytest.raises(ts.TeamServiceError):
        ts.update_team(team, name="titans", home_area="", by=captain)
    with pytest.raises(ts.TeamServiceError):
        ts.update_team(team, name=" ", home_area="", by=captain)
    ts.update_team(team, name="Vipers XI", home_area=" Adyar ", by=captain)
    team.refresh_from_db()
    assert (team.name, team.home_area) == ("Vipers XI", "Adyar")
    assert other.name == "Titans"
