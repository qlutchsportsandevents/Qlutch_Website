"""The captain's way in (/captain/): which step they're on, and where the button goes."""

from __future__ import annotations

from html import unescape
from urllib.parse import quote

import pytest
from django.urls import reverse

from matches.tests.factories import make_team, make_tournament, make_user
from teams.models import Team, TeamMembership
from tournaments.journey import captain_journey
from tournaments.models import Registration, Tournament

pytestmark = pytest.mark.django_db

S = Registration.Status
CAPTAIN = "/captain/"


def open_cup(name="Chennai Cup", **fields) -> Tournament:
    t = make_tournament(name, overs_per_innings=1, players_per_side=3)
    values = {
        "format": Tournament.Format.GROUPS_KNOCKOUT,
        "status": Tournament.Status.REGISTRATION,
        "max_teams": 8,
        "entry_fee": 2600,
        **fields,
    }
    for k, v in values.items():
        setattr(t, k, v)
    t.save()
    return t


@pytest.fixture
def cup():
    return open_cup()


@pytest.fixture
def team():
    team, squad = make_team("Chargers", players=3)
    team.captain = squad[0].user
    team.mate = squad[1].user
    return team


def enter(t, team, status=S.PENDING, **fields):
    return Registration.objects.create(tournament=t, team=team, status=status, **fields)


def page(client, url=CAPTAIN):
    response = client.get(url)
    assert response.status_code == 200
    html = unescape(response.content.decode())
    assert "{#" not in html  # a template comment split over two lines shows up as text
    return html


def states(journey):
    return [m["state"] for m in journey.marks]


def test_the_whole_way(client, cup):
    """A stranger gets from the first page to a group without ever losing their place."""
    html = page(client)
    assert "Bring your team to Qlutch" in html
    assert "8 places left" in html
    assert f"{reverse('login')}?next=%2Fcaptain%2F" in html

    user = make_user("new@example.com")
    client.force_login(user)
    register = reverse("tournaments:register", args=[cup.slug])
    new = f"{reverse('teams:new')}?next={quote(register, safe='')}"
    assert new in page(client)

    form = page(client, new)
    assert f'name="next" value="{register}"' in form
    response = client.post(new, {"name": "Newcomers", "next": register})
    assert response["Location"] == register
    team = Team.objects.get(name="Newcomers")

    html = page(client)
    assert "Enter Newcomers" in html
    assert "₹2,600 a team, 8 places left" in html

    # Add the players on the entry page itself, and stay there.
    here = f"{register}?team={team.pk}"
    assert f'name="next" value="{here}"' in page(client, register)
    response = client.post(
        reverse("teams:action", args=[team.slug]),
        {"action": "add", "names": "Arun\nVignesh", "next": here},
    )
    assert response["Location"] == here
    squad = [m.player_id for m in team.memberships.all()]
    response = client.post(register, {"team": team.pk, "players": squad}, follow=True)
    html = unescape(response.content.decode())
    reg = Registration.objects.get(team=team)
    assert response.redirect_chain[-1][0] == f"{CAPTAIN}?entry={reg.pk}"
    assert "Now it's with Qlutch" in html
    assert "Your entry fee is ₹2,600" in html
    assert "https://wa.me/918939915512?text=" in html

    Registration.objects.filter(pk=reg.pk).update(status=S.APPROVED)
    html = page(client)
    spin = reverse("tournaments:spin", args=[cup.slug])
    assert f"{spin}?team={team.pk}" in html
    client.post(spin, {"team": team.pk})
    reg.refresh_from_db()
    assert f"Group {reg.drawn_group} it is" in page(client)


def test_marks_follow_the_captain(cup, team):
    from django.contrib.auth.models import AnonymousUser

    assert states(captain_journey(AnonymousUser())) == ["on", "", "", "", ""]
    assert states(captain_journey(make_user())) == ["ok", "on", "", "", ""]
    assert states(captain_journey(team.captain)) == ["ok", "ok", "on", "", ""]
    reg = enter(cup, team)
    assert states(captain_journey(team.captain)) == ["ok", "ok", "ok", "on", ""]
    Registration.objects.filter(pk=reg.pk).update(status=S.APPROVED)
    assert states(captain_journey(team.captain)) == ["ok", "ok", "ok", "ok", "on"]
    Registration.objects.filter(pk=reg.pk).update(drawn_group="B")
    assert states(captain_journey(team.captain)) == ["ok"] * 5


def test_no_spin_in_a_round_robin(client, cup, team):
    Tournament.objects.update(format=Tournament.Format.ROUND_ROBIN)
    enter(cup, team, S.APPROVED)
    journey = captain_journey(team.captain)
    assert [m["name"] for m in journey.marks][-1] == "Get approved"
    assert states(journey) == ["ok"] * 4
    client.force_login(team.captain)
    html = page(client)
    assert "You're in" in html
    assert "pin for your group" not in html


def test_fee_already_paid(cup, team):
    enter(cup, team, payment_status=Registration.Payment.PAID)
    text = captain_journey(team.captain).text
    assert "fee" not in text
    assert "spin opens here" in text


def test_nothing_open(client, team):
    client.force_login(team.captain)
    assert "No tournament is open yet" in page(client)


def test_drafts_and_private_tournaments_stay_hidden(client, team):
    open_cup("Secret Draft", status=Tournament.Status.DRAFT)
    open_cup("Secret Private", is_public=False)
    assert "Secret" not in page(client)
    client.force_login(team.captain)
    assert "Secret" not in page(client)


def test_full_tournament(client, cup, team):
    Tournament.objects.update(max_teams=1)
    other, _ = make_team("Others", players=1)
    enter(cup, other, S.APPROVED)
    client.force_login(team.captain)
    assert "Chennai Cup is full" in page(client)
    assert "All 1 places are taken" in page(
        client, reverse("tournaments:register", args=[cup.slug])
    )
    enter(cup, team)
    html = page(client)
    assert "Ask us before you pay" in html
    assert "Your entry fee is" not in html


def test_choosing_between_tournaments(client, cup, team):
    second = open_cup("Adyar Open")
    client.force_login(team.captain)
    html = page(client)
    for t in (cup, second):
        assert reverse("tournaments:register", args=[t.slug]) in html
    enter(cup, team)
    html = page(client)
    assert "Now it's with Qlutch" in html
    assert "Adyar Open" in html


def test_the_most_urgent_entry_comes_first(client, cup, team):
    second = open_cup("Adyar Open")
    waiting = enter(cup, team)
    enter(second, team, S.APPROVED)
    client.force_login(team.captain)
    html = page(client)
    assert "Bowl for your group" in html
    assert "Your other entries" in html
    assert "Now it's with Qlutch" in page(client, f"{CAPTAIN}?entry={waiting.pk}").split("<h1")[1]


def test_refused_entry(client, cup, team):
    enter(cup, team, S.REJECTED)
    client.force_login(team.captain)
    assert "This entry wasn't accepted" in page(client)
    open_cup("Adyar Open")
    assert "Enter Chargers" in page(client)  # something better to do now


def test_other_peoples_entries_stay_theirs(client, cup, team):
    other, _ = make_team("Others", players=1)
    theirs = enter(cup, other)
    client.force_login(team.captain)
    html = page(client, f"{CAPTAIN}?entry={theirs.pk}")
    assert "Others" not in html
    assert page(client, f"{CAPTAIN}?entry=nonsense")


def test_names_are_escaped(client, cup, team):
    Team.objects.filter(pk=team.pk).update(name="<script>x</script>")
    client.force_login(team.captain)
    assert "<script>x" not in client.get(CAPTAIN).content.decode()


def test_never_cached(client):
    assert "no-store" in client.get(CAPTAIN)["Cache-Control"]


class TestAccountPage:
    def test_captain_sees_the_next_step(self, client, cup, team):
        client.force_login(team.captain)
        assert "Enter Chargers" in page(client, reverse("accounts:me"))

    def test_newcomer_is_asked_to_make_a_team(self, client, cup):
        client.force_login(make_user())
        assert "See all the steps" in page(client, reverse("accounts:me"))

    def test_players_and_staff_are_left_alone(self, client, cup, team):
        for user in (team.mate, make_user(is_staff=True)):
            client.force_login(user)
            assert "See all the steps" not in page(client, reverse("accounts:me"))


class TestEntryPage:
    def test_newcomer_makes_a_team_first(self, client, cup):
        client.force_login(make_user())
        url = reverse("tournaments:register", args=[cup.slug])
        assert client.get(url)["Location"] == f"{reverse('teams:new')}?next={quote(url, safe='')}"

    def test_names_typed_but_not_added_are_not_lost(self, client, cup, team):
        client.force_login(team.captain)
        url = reverse("tournaments:register", args=[cup.slug])
        squad = list(team.memberships.values_list("player_id", flat=True))
        post = {"team": team.pk, "players": squad, "names": "Arun\nChargers 1, Vignesh"}
        client.post(url, post)
        reg = Registration.objects.get(team=team)
        names = set(reg.squad.values_list("display_name", flat=True))
        assert {"Arun", "Vignesh"} < names
        assert len(names) == 5  # Chargers 1 was already there

    def test_a_refused_entry_adds_nobody_and_keeps_the_names(self, client, cup, team):
        client.force_login(team.captain)
        url = reverse("tournaments:register", args=[cup.slug])
        html = client.post(
            url, {"team": team.pk, "players": ["999999"], "names": "Arun"}
        ).content.decode()
        assert "Pick players who are in the team" in html
        assert ">Arun</textarea>" in html
        assert team.memberships.count() == 3

    def test_names_already_in_the_team_do_not_block_the_entry(self, client, cup, team):
        client.force_login(team.captain)
        url = reverse("tournaments:register", args=[cup.slug])
        client.post(
            url, {"team": team.pk, "players": [team.captain.player.pk], "names": "chargers 2"}
        )
        assert Registration.objects.filter(team=team).exists()
        assert client.get(f"{url}?team=abc").status_code == 200

    def test_player_of_a_team_gets_a_way_out(self, client, cup, team):
        client.force_login(team.mate)
        html = page(client, reverse("tournaments:register", args=[cup.slug]))
        assert "start your own team" in html


@pytest.mark.parametrize(
    "url", ["https://evil.example/", "//evil.example/", "/\\evil.example", "javascript:alert(1)"]
)
def test_next_never_leaves_the_site(client, team, url):
    client.force_login(team.captain)
    response = client.post(reverse("teams:new"), {"name": "Second", "next": url})
    assert response["Location"] == reverse("teams:manage", args=["second"])
    response = client.post(
        reverse("teams:action", args=[team.slug]), {"action": "add", "names": "Z", "next": url}
    )
    assert response["Location"] == reverse("teams:manage", args=[team.slug])


class TestSignInPage:
    def ask(self, client, next_url, agent="Mozilla/5.0"):
        url = f"{reverse('login')}?next={next_url}"
        return unescape(client.get(url, HTTP_USER_AGENT=agent).content.decode())

    def test_speaks_to_whoever_it_is(self, client):
        assert "Bring your team" in self.ask(client, CAPTAIN)
        assert "Join your team" in self.ask(client, "/join/abc/")
        assert "Play, score, follow" in self.ask(client, "/me/")

    def test_warns_inside_instagram(self, client, settings):
        settings.GOOGLE_CLIENT_ID = "web-client.apps.googleusercontent.com"
        assert "inside Instagram" in self.ask(client, CAPTAIN, "Mozilla/5.0 Instagram 300.0")
        assert "Open this page in your browser" not in self.ask(client, CAPTAIN)


def test_sign_in_link_is_in_the_menu(client, cup, team):
    overview = reverse("tournaments:overview", args=[cup.slug])
    for url in (reverse("core:home"), overview, CAPTAIN):
        assert ">Sign in</a>" in page(client, url)
    client.force_login(team.captain)
    for url in (reverse("core:home"), overview, CAPTAIN):
        assert ">Account</a>" in page(client, url)


def test_teammates_are_not_captains(client, cup, team):
    assert TeamMembership.objects.filter(player__user=team.mate).exists()
    client.force_login(team.mate)
    assert "Ask your captain for the invite link" in page(client)
