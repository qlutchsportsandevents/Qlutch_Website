"""M7 team pages: create, manage (captain only), join by link, captain XI, tournament entry."""

from __future__ import annotations

import pytest
from django.urls import reverse

from matches.models import Match, MatchSquad
from matches.tests.factories import make_match, make_player, make_team, make_tournament, make_user
from teams import services as ts
from teams.models import Team, TeamMembership
from tournaments.models import Registration, Tournament

pytestmark = pytest.mark.django_db


@pytest.fixture
def cap(client):
    user = make_user("cap@example.com")
    client.force_login(user)
    return user


def test_create_then_manage(client, cap):
    assert client.get(reverse("teams:new")).status_code == 200
    response = client.post(reverse("teams:new"), {"name": "Vipers", "home_area": "Velachery"})
    team = Team.objects.get(name="Vipers")
    assert response["Location"] == reverse("teams:manage", args=[team.slug])
    response = client.post(reverse("teams:new"), {"name": "vipers"})
    assert "already a team" in response.content.decode()

    page = client.get(reverse("teams:manage", args=[team.slug])).content.decode()
    assert "Make an invite link" in page
    client.post(reverse("teams:action", args=[team.slug]), {"action": "invite"})
    page = client.get(reverse("teams:manage", args=[team.slug])).content.decode()
    invite = ts.current_invite(team)
    assert f"/join/{invite.token}/" in page
    assert "https://wa.me/?text=" in page

    client.post(
        reverse("teams:manage", args=[team.slug]), {"name": "Vipers XI", "home_area": "Adyar"}
    )
    team.refresh_from_db()
    assert team.name == "Vipers XI"
    response = client.post(reverse("teams:manage", args=[team.slug]), {"name": " "})
    assert response.status_code == 200


def test_join_by_link(client, cap):
    team = ts.create_team(cap, "Vipers")
    invite = ts.new_invite(team, by=cap)
    url = reverse("teams:join", args=[invite.token])
    client.logout()
    response = client.get(url)
    assert reverse("login") in response["Location"]  # sign in first, then back here

    ravi = make_user("ravi@example.com")
    client.force_login(ravi)
    assert "Join team" in client.get(url).content.decode()
    response = client.post(url)
    assert response["Location"] == reverse("teams:detail", args=[team.slug])
    assert "already in this team" in client.get(url).content.decode()
    response = client.post(url, follow=True)
    assert "already in" in response.content.decode()
    detail = client.get(reverse("teams:detail", args=[team.slug])).content.decode()
    assert ravi.player.display_name in detail
    assert "Leave Vipers" in detail
    assert reverse("teams:manage", args=[team.slug]) not in detail

    ts.new_invite(team, by=cap)  # the old link stops working
    client.force_login(make_user("late@example.com"))
    assert "expired" in client.get(url).content.decode()
    response = client.post(url, follow=True)
    assert "Ask your captain for a new one" in response.content.decode()


def test_manage_is_captain_only(client, cap):
    team = ts.create_team(make_user("owner@example.com"), "Vipers")
    assert client.get(reverse("teams:manage", args=[team.slug])).status_code == 403
    act = reverse("teams:action", args=[team.slug])
    assert client.post(act, {"action": "invite"}).status_code == 403
    client.force_login(make_user("boss@example.com", is_staff=True))
    assert client.get(reverse("teams:manage", args=[team.slug])).status_code == 200


def test_captain_actions(client, cap):
    team = ts.create_team(cap, "Vipers")
    invite = ts.new_invite(team, by=cap)
    ravi, sam = make_user("ravi@example.com"), make_user("sam@example.com")
    ts.join_team(invite, ravi)
    ts.join_team(invite, sam)
    act = reverse("teams:action", args=[team.slug])
    client.post(act, {"action": "vice", "player": sam.player.pk})
    client.post(act, {"action": "remove", "player": sam.player.pk})
    response = client.post(act, {"action": "nope", "player": ravi.player.pk}, follow=True)
    assert "isn&#x27;t available" in response.content.decode()
    response = client.post(act, {"action": "remove", "player": cap.player.pk}, follow=True)
    assert "Make someone else captain" in response.content.decode()
    response = client.post(act, {"action": "captain", "player": ravi.player.pk})
    assert response["Location"] == reverse("teams:detail", args=[team.slug])
    roles = dict(
        team.memberships.filter(status="active").values_list("player__user__email", "role")
    )
    assert roles == {"ravi@example.com": "captain", "cap@example.com": "vice"}
    # Now a vice-captain, the old captain can leave.
    response = client.post(act, {"action": "leave"})
    assert response["Location"] == reverse("accounts:me")


def test_captain_cannot_leave(client, cap):
    team = ts.create_team(cap, "Vipers")
    response = client.post(
        reverse("teams:action", args=[team.slug]), {"action": "leave"}, follow=True
    )
    assert "Make someone else captain" in response.content.decode()


def test_captain_adds_players_by_name(client, cap):
    team = ts.create_team(cap, "Vipers")
    act = reverse("teams:action", args=[team.slug])
    manage = reverse("teams:manage", args=[team.slug])
    page = client.post(act, {"action": "add", "names": "Arun\nVignesh"}, follow=True)
    assert "2 players added" in page.content.decode()
    page = client.get(manage).content.decode()
    assert "Arun" in page
    assert "no account yet" in page
    page = client.post(act, {"action": "add", "names": "arun"}, follow=True).content.decode()
    assert "in the team yet" in page
    client.force_login(make_user("other@example.com"))
    assert client.post(act, {"action": "add", "names": "Spy"}).status_code == 403


def test_manage_lists_tournaments_to_enter(client, cap):
    team = ts.create_team(cap, "Vipers")
    cup = make_tournament("Open Cup")
    manage = reverse("teams:manage", args=[team.slug])
    assert "Open Cup" not in client.get(manage).content.decode()  # still a draft
    Tournament.objects.filter(pk=cup.pk).update(status=Tournament.Status.REGISTRATION)
    page = client.get(manage).content.decode()
    assert "Open Cup" in page
    assert reverse("tournaments:register", args=[cup.slug]) in page
    reg = Registration.objects.create(tournament=cup, team=team)
    assert "Waiting for Qlutch" in client.get(manage).content.decode()
    reg.status = Registration.Status.APPROVED
    reg.save()
    assert "You&#x27;re in" in client.get(manage).content.decode() or "You're in" in (
        client.get(manage).content.decode()
    )


def test_join_and_pick_your_name(client, cap):
    team = ts.create_team(cap, "Vipers")
    (arun,) = ts.add_players(team, "Arun", by=cap)
    url = reverse("teams:join", args=[ts.new_invite(team, by=cap).token])
    user = make_user("arun@example.com")
    client.force_login(user)
    page = client.get(url).content.decode()
    assert "Which one is you?" in page
    assert "Arun" in page
    assert "Pick your name again" in (
        client.post(url, {"claim": "x"}, follow=True).content.decode()
    )
    client.post(url, {"claim": arun.pk})
    user.refresh_from_db()
    assert team.memberships.filter(status="active", player__user=user).count() == 1
    assert team.memberships.filter(status="active").count() == 2  # no duplicate Arun


class TestCaptainXI:
    def test_players_without_an_account_can_play(self, client):
        a_team, a_squad = make_team("Avadi", players=3)
        b = make_team("Besant", players=3)
        ghost = make_player("Ghost", with_user=False)
        TeamMembership.objects.create(team=a_team, player=ghost)
        match = Match.objects.create(team_a=a_team, team_b=b[0])
        url = reverse("public:captain_squad", args=[match.pk])

        client.force_login(a_squad[1].user)  # not the captain
        assert client.get(url).status_code == 403
        client.force_login(a_squad[0].user)
        page = client.get(url).content.decode()
        assert "Ghost" in page
        assert "disabled" not in page

        client.post(url, {"players": [ghost.pk, a_squad[0].pk]})
        assert MatchSquad.objects.filter(match=match, player=ghost, is_playing=True).exists()

        client.post(url, {"players": [p.pk for p in a_squad]})
        assert MatchSquad.objects.filter(match=match, team=a_team, is_playing=True).count() == 3
        response = client.post(url, {"players": ["x"]}, follow=True)
        assert "Pick the players again" in response.content.decode()

        Match.objects.filter(pk=match.pk).update(status=Match.Status.LIVE)
        assert "XI is fixed" in client.get(url).content.decode()

    def test_captain_of_both_sides_switches_team(self, client):
        a = make_team("Avadi", players=2)
        b_team, b_squad = make_team("Besant", players=2)
        TeamMembership.objects.filter(team=b_team, role="captain").delete()
        TeamMembership.objects.create(team=b_team, player=a[1][0], role="captain")
        match = make_match(a, (b_team, b_squad))
        client.force_login(a[1][0].user)
        url = reverse("public:captain_squad", args=[match.pk])
        assert "Avadi XI" in client.get(url).content.decode()
        assert "Besant XI" in client.get(url + f"?team={b_team.pk}").content.decode()

    def test_tournament_pool_is_the_registered_squad(self, client):
        t = make_tournament(players_per_side=3)
        a_team, a_squad = make_team("Avadi", players=3)
        b = make_team("Besant", players=3)
        reg = Registration.objects.create(
            tournament=t, team=a_team, status=Registration.Status.APPROVED
        )
        reg.squad.set(a_squad[:2])
        match = Match.objects.create(team_a=a_team, team_b=b[0], tournament=t)
        client.force_login(a_squad[0].user)
        page = client.get(reverse("public:captain_squad", args=[match.pk])).content.decode()
        assert a_squad[1].display_name in page
        assert a_squad[2].display_name not in page


class TestRegister:
    @pytest.fixture
    def cup(self):
        t = make_tournament()
        t.status = Tournament.Status.REGISTRATION
        t.save()
        return t

    def test_captain_enters_their_team(self, client, cup):
        team, squad = make_team("Avadi", players=3)
        client.force_login(squad[0].user)
        url = reverse("tournaments:register", args=[cup.slug])
        overview = client.get(reverse("tournaments:overview", args=[cup.slug])).content.decode()
        assert url in overview
        page = client.get(url).content.decode()
        assert "Avadi squad for this tournament" in page
        client.post(url, {"team": team.pk, "players": [squad[0].pk, squad[1].pk]})
        reg = Registration.objects.get(tournament=cup, team=team)
        assert reg.status == Registration.Status.PENDING
        assert reg.squad.count() == 2
        assert "waiting for Qlutch to confirm" in client.get(url).content.decode()
        response = client.post(url, {"team": team.pk, "players": [squad[0].pk]}, follow=True)
        assert "already entered" in response.content.decode()

    def test_bad_squad_and_choosing_a_team(self, client, cup):
        team, squad = make_team("Avadi", players=2)
        other, _ = make_team("Besant", players=2)
        TeamMembership.objects.filter(team=other, role="captain").delete()
        TeamMembership.objects.create(team=other, player=squad[0], role="captain")
        client.force_login(squad[0].user)
        url = reverse("tournaments:register", args=[cup.slug])
        page = client.get(url).content.decode()
        assert "Which team" in page
        response = client.post(url, {"team": team.pk, "players": ["x"]}, follow=True)
        assert "Pick the players again" in response.content.decode()
        response = client.post(url, {"team": team.pk}, follow=True)
        assert "Pick players who are in the team" in response.content.decode()

    def test_closed_and_not_a_captain(self, client, cup):
        _, squad = make_team("Avadi", players=2)
        client.force_login(squad[1].user)
        url = reverse("tournaments:register", args=[cup.slug])
        assert "Only a team" in client.get(url).content.decode()
        cup.status = Tournament.Status.LIVE
        cup.save()
        assert "taking entries right now" in client.get(url).content.decode()
