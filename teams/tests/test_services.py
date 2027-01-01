"""M7: creating teams, invite links, joining, captaincy and leaving."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.models import PlayerProfile
from core.models import AuditLog
from matches.models import MatchSquad
from matches.tests.factories import make_match, make_team, make_tournament, make_user
from teams import services as ts
from teams.models import TeamInvite, TeamMembership
from tournaments import services as tour
from tournaments.models import Tournament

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
    with pytest.raises(ts.TeamServiceError, match="a word we don't allow"):
        ts.create_team(captain, "Shit FC")
    with pytest.raises(ts.TeamServiceError, match="a word we don't allow"):
        ts.update_team(team, name="Shit FC", home_area="", by=captain)
    with pytest.raises(ts.TeamServiceError, match="a word we don't allow"):
        ts.add_players(team, "Asha, Shit", by=captain)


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


class TestPlayersWithoutAccounts:
    def test_names_are_cleaned_and_not_repeated(self, team, captain):
        added = ts.add_players(team, " Arun  Kumar \n\nVignesh, arun kumar", by=captain)
        assert [p.display_name for p in added] == ["Arun Kumar", "Vignesh"]
        assert all(p.user is None for p in added)
        assert ts.unclaimed_players(team) == added
        for bad in ("", "  \n ", "VIGNESH", "x" * 61):
            with pytest.raises(ts.TeamServiceError) as e:
                ts.add_players(team, bad, by=captain)
            assert e.value.code == ts.BAD_PLAYERS

    def test_team_size_limit(self, team, captain):
        names = "\n".join(f"P{i}" for i in range(ts.MAX_PLAYERS))  # plus the captain
        with pytest.raises(ts.TeamServiceError):
            ts.add_players(team, names, by=captain)
        assert ts.unclaimed_players(team) == []

    def test_the_squad_follows_the_team_until_the_tournament_closes(self, team, captain):
        cup = make_tournament()
        cup.status = Tournament.Status.REGISTRATION
        cup.save()
        reg = tour.captain_register(cup, team, by=captain)
        (arun,) = ts.add_players(team, "Arun", by=captain)
        ravi = make_user("ravi@example.com")
        ts.join_team(ts.new_invite(team, by=captain), ravi)
        assert set(reg.squad.all()) == {captain.player, arun, ravi.player}
        ts.remove_member(team, ravi.player, by=captain)
        assert ravi.player not in reg.squad.all()

        cup.status = Tournament.Status.LIVE
        cup.save()
        (sub,) = ts.add_players(team, "Sub", by=captain)
        assert sub in reg.squad.all()
        ts.remove_member(team, arun, by=captain)
        assert set(reg.squad.all()) == {captain.player, sub}

        cup.status = Tournament.Status.COMPLETED
        cup.save()
        (late,) = ts.add_players(team, "Late", by=captain)
        assert late not in reg.squad.all()

    def test_removing_a_typo_leaves_nothing_behind(self, team, captain):
        (typo,) = ts.add_players(team, "Aurn", by=captain)
        pk = typo.pk
        ts.remove_member(team, typo, by=captain)
        assert not PlayerProfile.objects.filter(pk=pk).exists()

    def test_cannot_be_captain(self, team, captain):
        (arun,) = ts.add_players(team, "Arun", by=captain)
        with pytest.raises(ts.TeamServiceError) as e:
            ts.transfer_captaincy(team, arun, by=captain)
        assert e.value.code == ts.NEEDS_ACCOUNT

    def test_claim_before_playing_keeps_your_own_profile(self, team, captain):
        (arun,) = ts.add_players(team, "Arun", by=captain)
        cup = make_tournament()
        reg = tour.add_registration(cup, team, by=captain)
        user = make_user("arun@example.com")
        invite = ts.new_invite(team, by=captain)
        m = ts.join_team(invite, user, claim=arun.pk)
        assert m.player == user.player
        assert user.player in reg.squad.all()
        assert not PlayerProfile.objects.filter(pk=arun.pk).exists()

    def test_claim_after_playing_keeps_the_matches(self, team, captain):
        players = ts.add_players(team, "Arun\nVignesh", by=captain)
        other = make_team("Others", players=2)
        make_match((team, players), other)
        user = make_user("arun@example.com")
        ts.create_team(user, "My other team")  # already has a profile and a team
        user.player.phone = "9876543210"
        user.player.save()
        invite = ts.new_invite(team, by=captain)
        ts.join_team(invite, user, claim=players[0].pk)
        user = type(user).objects.get(pk=user.pk)
        assert user.player.pk == players[0].pk
        assert user.player.phone == "9876543210"
        assert MatchSquad.objects.filter(player=user.player).count() == 1
        assert user.player.memberships.filter(role=Role.CAPTAIN).count() == 1

    def test_bad_claims(self, team, captain):
        arun, vig = ts.add_players(team, "Arun\nVignesh", by=captain)
        invite = ts.new_invite(team, by=captain)
        ts.join_team(invite, make_user("a@example.com"), claim=arun.pk)
        stranger = make_team("Others", players=1)[1][0]
        played = make_team("Played", players=2)
        make_match(played, make_team("More", players=2))
        make_match((team, [vig, captain.player]), make_team("Third", players=2))
        for user, claim in (
            (make_user("b@example.com"), arun.pk),  # taken
            (make_user("c@example.com"), stranger.pk),  # another team's player
            (make_user("d@example.com"), captain.player.pk),
            (played[1][0].user, vig.pk),  # both already have matches
        ):
            with pytest.raises(ts.TeamServiceError) as e:
                ts.join_team(invite, user, claim=claim)
            assert e.value.code == ts.CANNOT_CLAIM
