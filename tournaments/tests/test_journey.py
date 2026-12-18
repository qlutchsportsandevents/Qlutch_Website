"""The captain's way in (/captain/): which step they're on, and where the button goes."""

from __future__ import annotations

from html import unescape

import pytest
from django.urls import reverse

from matches.models import Match
from matches.tests.factories import make_team, make_tournament, make_user
from teams.models import Team, TeamMembership
from teams.services import create_team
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
    """A stranger signs in, names a team and spins, and does nothing else."""
    html = page(client)
    assert "Bring your team to Qlutch" in html
    assert "8 places left" in html
    assert f"{reverse('login')}?next=%2Fcaptain%2F" in html

    client.force_login(make_user("new@example.com"))
    register = reverse("tournaments:register", args=[cup.slug])
    html = page(client)
    assert "Name your team" in html
    assert f'action="{register}"' in html
    assert "₹2,600 a team, 8 places left" in html

    response = client.post(register, {"name": " New  comers "})
    team = Team.objects.get(name="New comers")
    reg = Registration.objects.get(team=team)
    assert reg.status == S.APPROVED
    assert [p.user.email for p in reg.squad.all()] == ["new@example.com"]
    spin = reverse("tournaments:spin", args=[cup.slug])
    assert response["Location"] == f"{spin}?team={team.pk}"
    assert "Bowl it" in page(client, response["Location"])
    assert "Bowl for your group" in page(client)  # left without spinning, came back

    client.post(spin, {"team": team.pk})
    reg.refresh_from_db()
    html = page(client)
    assert f"Group {reg.drawn_group} it is" in html
    assert "Your entry fee is ₹2,600" in html
    assert "https://wa.me/918939915512?text=" in html


def test_marks_follow_the_captain(cup, team):
    from django.contrib.auth.models import AnonymousUser

    assert states(captain_journey(AnonymousUser())) == ["on", "", ""]
    assert states(captain_journey(make_user())) == ["ok", "on", ""]
    assert states(captain_journey(team.captain)) == ["ok", "ok", "on"]
    reg = enter(cup, team, S.APPROVED)
    assert states(captain_journey(team.captain)) == ["ok", "ok", "on"]
    Registration.objects.filter(pk=reg.pk).update(drawn_group="B")
    assert states(captain_journey(team.captain)) == ["ok"] * 3


def test_no_spin_in_a_round_robin(client, cup, team):
    Tournament.objects.update(format=Tournament.Format.ROUND_ROBIN)
    client.force_login(team.captain)
    html = page(client)
    assert "Enter Chargers" in html
    assert "pin for your group" not in html
    url = reverse("tournaments:register", args=[cup.slug])
    html = unescape(client.post(url, {"team": team.pk}, follow=True).content.decode())
    assert "You're in" in html
    assert "pin for your group" not in html
    journey = captain_journey(team.captain)
    assert [m["name"] for m in journey.marks][-1] == "Enter"
    assert states(journey) == ["ok"] * 3


def test_fee_already_paid(cup, team):
    enter(cup, team, S.APPROVED, payment_status=Registration.Payment.PAID, drawn_group="A")
    journey = captain_journey(team.captain)
    assert "fee" not in journey.text
    assert journey.action.label == "See the tournament"


def test_entered_by_staff_and_not_approved_yet(client, cup, team):
    """The captain takes the place themselves instead of waiting."""
    reg = enter(cup, team)
    client.force_login(team.captain)
    assert "Enter and spin" in page(client)
    url = reverse("tournaments:register", args=[cup.slug])
    assert "Enter and spin" in page(client, url)
    client.post(url, {"team": team.pk})
    reg.refresh_from_db()
    assert reg.status == S.APPROVED
    Registration.objects.filter(pk=reg.pk).update(status=S.PENDING)
    Tournament.objects.update(status=Tournament.Status.LIVE)
    assert "Now it's with Qlutch" in page(client)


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
    url = reverse("tournaments:register", args=[cup.slug])
    assert "All 1 places are taken" in page(client, url)
    client.post(url, {"team": team.pk})
    assert not Registration.objects.filter(team=team).exists()
    # A newcomer isn't left with a team they made for nothing.
    client.force_login(make_user("new@example.com"))
    assert "Then pick a tournament" in page(client)
    html = unescape(client.post(url, {"name": "Too Late"}).content.decode())
    assert "places in Chennai Cup are taken" in html
    assert not Team.objects.filter(name="Too Late").exists()


def test_choosing_between_tournaments(client, cup, team):
    second = open_cup("Adyar Open")
    client.force_login(team.captain)
    html = page(client)
    assert "Pick a tournament" in html
    for t in (cup, second):
        assert reverse("tournaments:register", args=[t.slug]) in html
    enter(cup, team, S.APPROVED)
    html = page(client)
    assert "Bowl for your group" in html
    assert "Adyar Open" in html


def test_naming_a_team_with_several_tournaments_open(client, cup):
    open_cup("Adyar Open")
    client.force_login(make_user())
    html = page(client)
    assert f'action="{reverse("teams:new")}"' in html
    assert f'name="next" value="{CAPTAIN}"' in html
    response = client.post(
        reverse("teams:new"), {"name": "Newcomers", "next": CAPTAIN}, follow=True
    )
    assert response.redirect_chain[-1][0] == CAPTAIN
    assert "Choose where Newcomers plays" in response.content.decode()


def test_the_most_urgent_entry_comes_first(client, cup, team):
    second = open_cup("Adyar Open")
    done = enter(cup, team, S.APPROVED, drawn_group="A")
    enter(second, team, S.APPROVED)
    client.force_login(team.captain)
    html = page(client)
    assert "Bowl for your group" in html
    assert "Your other entries" in html
    assert "Group A it is" in page(client, f"{CAPTAIN}?entry={done.pk}").split("<h1")[1]


def test_refused_entry(client, cup, team):
    enter(cup, team, S.REJECTED)
    client.force_login(team.captain)
    assert "This entry wasn't accepted" in page(client)
    url = reverse("tournaments:register", args=[cup.slug])
    html = unescape(client.post(url, {"team": team.pk}).content.decode())
    assert "isn't in Chennai Cup any more" in html
    assert Registration.objects.get().status == S.REJECTED
    open_cup("Adyar Open")
    assert "Enter and spin" in page(client)  # something better to do now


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
        assert "Enter and spin" in page(client, reverse("accounts:me"))

    def test_newcomer_is_asked_to_make_a_team(self, client, cup):
        client.force_login(make_user())
        assert "See all the steps" in page(client, reverse("accounts:me"))

    def test_players_and_staff_are_left_alone(self, client, cup, team):
        for user in (team.mate, make_user(is_staff=True)):
            client.force_login(user)
            assert "See all the steps" not in page(client, reverse("accounts:me"))


class TestEntryPage:
    @pytest.fixture
    def url(self, cup):
        return reverse("tournaments:register", args=[cup.slug])

    def test_name_is_needed_and_must_be_free(self, client, cup, team, url):
        client.force_login(make_user())
        for name, problem in (
            ("  ", "Give your team a name"),
            ("x" * 61, "Give your team a name"),
            ("chargers", "already a team called chargers"),
        ):
            html = unescape(client.post(url, {"name": name}).content.decode())
            assert problem in html
            assert f'value="{name}"' in html  # still there to correct
        assert not Registration.objects.exists()
        assert Team.objects.count() == 1

    def test_double_tap_makes_one_team(self, client, cup, url):
        client.force_login(make_user())
        for _ in range(2):
            response = client.post(url, {"name": "Newcomers"})
            assert "/spin/" in response["Location"]
        assert Team.objects.count() == Registration.objects.count() == 1

    def test_one_team_each(self, client, cup, team, url):
        enter(cup, team, S.WITHDRAWN)  # a new name is no way back in
        client.force_login(team.captain)
        html = unescape(client.post(url, {"name": "Second"}).content.decode())
        assert "You already have a team in Chennai Cup" in html
        assert not Team.objects.filter(name="Second").exists()

    def test_captain_of_two_teams_picks_one(self, client, cup, team, url):
        second = create_team(team.captain, "Second")
        client.force_login(team.captain)
        assert "Pick your team" in page(client)
        html = page(client, url)
        assert "Which team?" in html
        client.post(url, {"team": second.pk})
        reg = Registration.objects.get()
        assert reg.team == second
        response = client.get(f"{url}?team={team.pk}", follow=True)
        assert response.redirect_chain[-1][0] == f"{CAPTAIN}?entry={reg.pk}"
        assert "one team in Chennai Cup" in response.content.decode()

    def test_somebody_elses_team(self, client, cup, team, url):
        client.force_login(make_user())
        client.post(url, {"team": team.pk})
        client.post(url, {"team": "abc"})
        assert not Registration.objects.exists()

    def test_closed_once_the_fixtures_are_made(self, client, cup, team, url):
        client.force_login(team.captain)
        Match.objects.create(tournament=cup)
        assert "isn't taking entries" in page(client, url)
        client.post(url, {"team": team.pk})
        assert not Registration.objects.exists()
        assert "No tournament is open yet" in page(client)

    def test_player_of_a_team_is_told_to_ask(self, client, cup, team, url):
        client.force_login(team.mate)
        assert "Only its captain can enter it" in page(client, url)

    def test_drafts_stay_hidden(self, client, team):
        draft = open_cup("Secret", status=Tournament.Status.DRAFT)
        client.force_login(team.captain)
        url = reverse("tournaments:register", args=[draft.slug])
        assert client.get(url).status_code == 404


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
