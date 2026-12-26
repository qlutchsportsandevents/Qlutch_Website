"""Nobody reaches another organiser's event. The first test reads the URL list, so a new staff
page is covered the day it is added."""

from __future__ import annotations

import pytest
from django.core import mail
from django.urls import reverse

from core.permissions import can_run, can_score, organises, scorer_matches
from matches.models import Match
from matches.tests.factories import make_group, make_match, make_team, make_tournament, make_user
from organisers import services
from organisers.models import AccessInvite, Organiser, OrganiserMember
from teams.models import Team
from tournaments import services as ts
from tournaments.models import Registration, Tournament, TournamentScorer
from tournaments.staff_urls import urlpatterns

pytestmark = pytest.mark.django_db

Role = AccessInvite.Role


def make_organiser(name="Smash Club", role="owner"):
    organiser = Organiser.objects.create(name=name, whatsapp="919800000001", email="o@smash.test")
    user = make_user(f"{organiser.slug}@example.com")
    OrganiserMember.objects.create(organiser=organiser, user=user, role=role)
    return organiser, user


def event(organiser, name):
    """A tournament with a team and a match."""
    t = make_tournament(name, overs_per_innings=1, players_per_side=3)
    t.organiser, t.status = organiser, Tournament.Status.REGISTRATION
    t.save()
    sides = [make_team(f"{name} {x}", players=3) for x in "AB"]
    for team, squad in sides:
        Registration.objects.create(tournament=t, team=team, status="approved").squad.set(squad)
    group = make_group(t, [team for team, _ in sides])
    return t, make_match(*sides, tournament=t, group=group)


def staff_pages(t, match):
    """Every page under /staff/ about one tournament or match."""
    reg = t.registrations.first()
    for p in urlpatterns:
        route = str(p.pattern)
        if "slug" in route:
            pk = {"pk": reg.pk} if "<int:pk>" in route else {}
            yield p.name, reverse(f"staff:{p.name}", kwargs={"slug": t.slug, **pk})
        elif "pk" in route:
            yield p.name, reverse(f"staff:{p.name}", kwargs={"pk": match.pk})


def test_every_staff_page_is_closed_to_other_organisers(client):
    _ours, me = make_organiser("Ours")
    theirs, _ = make_organiser("Theirs")
    foreign = [event(theirs, "Their Cup"), event(None, "Qlutch Cup")]
    client.force_login(me)
    seen = 0
    for t, match in foreign:
        for name, url in staff_pages(t, match):
            for method in (client.get, client.post):
                assert method(url).status_code in (403, 404), f"{name} let an outsider in"
            seen += 1
    assert seen == 2 * (len(urlpatterns) - 2)  # all but the index and "new tournament"


def test_an_organiser_opens_every_page_of_their_own(client):
    organiser, me = make_organiser()
    t, match = event(organiser, "Our Cup")
    client.force_login(me)
    for name, url in staff_pages(t, match):
        status = client.get(url).status_code
        if name == "admin_action":
            assert status == 403  # making Qlutch admins stays with Qlutch
        else:
            assert status in (200, 405), name


def test_nobody_but_qlutch_makes_an_admin(client):
    organiser, me = make_organiser()
    t, _ = event(organiser, "Our Cup")
    client.force_login(me)
    url = reverse("staff:admin_action", args=[t.slug])
    assert client.post(url, {"action": "add", "email": me.email}).status_code == 403
    me.refresh_from_db()
    assert not me.groups.exists()
    page = client.get(reverse("staff:crew", args=[t.slug])).content.decode()
    assert "Admins" not in page


def test_index_lists_only_their_tournaments(client):
    organiser, me = make_organiser()
    event(organiser, "Our Cup")
    event(None, "Qlutch Cup")
    client.force_login(me)
    page = client.get(reverse("staff:index")).content.decode()
    assert "Our Cup" in page
    assert "Qlutch Cup" not in page
    client.force_login(make_user(is_staff=True))
    page = client.get(reverse("staff:index")).content.decode()
    assert "Our Cup" in page
    assert "Qlutch Cup" in page


def test_company_replies_are_for_qlutch_only(client):
    _, owner = make_organiser()
    link = reverse("corporate:replies")
    client.force_login(owner)
    assert link not in client.get(reverse("staff:index")).content.decode()
    assert client.get(link).status_code == 403
    client.force_login(make_user(is_staff=True))
    assert link in client.get(reverse("staff:index")).content.decode()
    assert client.get(link).status_code == 200


def test_a_new_tournament_belongs_to_its_organiser(client):
    from tournaments.tests.test_views import rules_post

    organiser, me = make_organiser()
    client.force_login(me)
    data = rules_post() | {"name": "Smash Open", "format": "round_robin", "entry_fee": "0"}
    # Naming someone else's organiser changes nothing: there's no such field for them.
    other, _ = make_organiser("Other")
    client.post(reverse("staff:tournament_new"), data | {"organiser": other.pk, "is_public": "on"})
    assert Tournament.objects.get(name="Smash Open").organiser == organiser


def test_suspended_organisers_disappear(client):
    organiser, me = make_organiser()
    t, match = event(organiser, "Our Cup")
    scorer = make_user()
    TournamentScorer.objects.create(tournament=t, user=scorer)
    overview = reverse("tournaments:overview", args=[t.slug])
    live = reverse("public:live", args=[match.pk])
    assert client.get(overview).status_code == client.get(live).status_code == 200
    assert can_score(scorer, match)
    assert can_run(me, t)

    services.set_active(organiser, False, by=make_user(is_staff=True))
    match = Match.objects.get(pk=match.pk)
    assert client.get(overview).status_code == client.get(live).status_code == 404
    assert not can_score(scorer, match)
    assert not can_score(me, match)
    assert not can_run(me, match.tournament)
    for user in (me, scorer):
        assert not Match.objects.filter(scorer_matches(user)).exists()


def test_scorer_matches_agrees_with_can_score():
    organiser, me = make_organiser()
    event(organiser, "Our Cup")
    event(None, "Qlutch Cup")
    quick = make_match(make_team("Q1"), make_team("Q2"), created_by=me)
    found = set(Match.objects.filter(scorer_matches(me)).distinct())
    assert quick in found
    assert found == {m for m in Match.objects.all() if can_score(me, m)}


def test_other_peoples_events_stay_off_qlutch_pages(client):
    organiser, _ = make_organiser()
    t, match = event(organiser, "Smash Open")
    Match.objects.filter(pk=match.pk).update(status=Match.Status.LIVE)
    assert client.get(reverse("api:live")).json() == {"matches": []}
    assert "Smash Open" not in client.get(reverse("core:home")).content.decode()
    t.matches.all().delete()
    assert "Smash Open" not in client.get(reverse("captain")).content.decode()
    assert client.get(reverse("tournaments:register", args=[t.slug])).status_code == 302  # sign in


def test_captains_deal_with_the_organiser(client, django_capture_on_commit_callbacks):
    organiser, _ = make_organiser()
    t = make_tournament("Smash Open")
    t.organiser, t.status, t.entry_fee = organiser, "registration", 500
    t.save()
    captain = make_user("cap@example.com")
    client.force_login(captain)
    Team.objects.create(name="Chargers")  # Qlutch has one: no clash with this organiser's
    url = reverse("tournaments:register", args=[t.slug])
    with django_capture_on_commit_callbacks(execute=True):
        page = client.post(url, {"name": "Chargers"}, follow=True).content.decode()
    team = Team.objects.get(name="Chargers", organiser=organiser)
    assert "wa.me/919800000001" in page
    assert "Hi%20Smash%20Club" in page
    to_organiser = next(m for m in mail.outbox if m.to == ["o@smash.test"])
    assert "cap@example.com" in to_organiser.body
    assert not any("staff@qlutch.test" in m.to for m in mail.outbox)
    assert team.memberships.get().player.user == captain


def test_organisers_cannot_look_up_emails_or_phones(client):
    organiser, me = make_organiser()
    t, match = event(organiser, "Our Cup")
    make_user("someone@example.com")
    client.force_login(me)
    add = {"action": "add", "email": "someone@example.com"}
    assert client.post(reverse("staff:tournament_scorers", args=[t.slug]), add).status_code == 403
    add["action"] = "add_scorer"
    assert client.post(reverse("staff:match_action", args=[match.pk]), add).status_code == 403
    reg = ts.create_team_for(t, "Newcomers", "", by=me)
    captain, _ = make_team("Tmp", players=1)
    member = captain.memberships.get()
    member.player.phone = "9999912345"
    member.player.save()
    member.team = reg.team
    member.save()
    page = client.get(reverse("teams:manage", args=[reg.team.slug]))
    assert page.status_code == 200
    assert "9999912345" not in page.content.decode()


class TestLinks:
    def test_scorer_link(self, client):
        organiser, me = make_organiser()
        t, match = event(organiser, "Our Cup")
        client.force_login(me)
        client.post(reverse("staff:tournament_scorers", args=[t.slug]), {"action": "link"})
        invite = AccessInvite.objects.get(tournament=t)
        url = reverse("organisers:invite", args=[invite.token])
        assert invite.token in client.get(reverse("staff:crew", args=[t.slug])).content.decode()

        scorer = make_user()
        client.force_login(scorer)
        assert client.get(url).status_code == 200
        assert not can_score(scorer, match)  # opening it isn't accepting it
        for _ in range(2):
            assert client.post(url).status_code == 302
        invite.refresh_from_db()
        assert invite.uses == 1
        assert can_score(scorer, match)
        assert not can_run(scorer, t)

    def test_owner_link_works_once(self, client):
        organiser = Organiser.objects.create(name="New", whatsapp="919800000002", email="n@n.test")
        invite = services.new_invite(Role.OWNER, organiser=organiser, by=make_user())
        first, second = make_user(), make_user()
        services.accept_invite(invite, first)
        with pytest.raises(services.OrganiserError):
            services.accept_invite(invite, second)
        assert organiser.members.get().role == "owner"

    def test_a_manager_can_become_an_owner_by_link_but_never_the_reverse(self):
        organiser, me = make_organiser()
        manager = make_user()
        for role in (Role.MANAGER, Role.OWNER, Role.MANAGER):
            services.accept_invite(services.new_invite(role, organiser=organiser, by=me), manager)
        assert organiser.members.get(user=manager).role == "owner"

    def test_a_new_link_kills_the_old_one(self):
        organiser, me = make_organiser()
        old = services.new_invite(Role.MANAGER, organiser=organiser, by=me)
        services.new_invite(Role.MANAGER, organiser=organiser, by=me)
        with pytest.raises(services.OrganiserError):
            services.accept_invite(old, make_user())

    def test_managers_cannot_change_who_works_there(self, client):
        organiser, _ = make_organiser()
        manager = make_user()
        OrganiserMember.objects.create(organiser=organiser, user=manager, role="manager")
        client.force_login(manager)
        url = reverse("organisers:people", args=[organiser.slug])
        assert client.get(url).status_code == 200
        assert client.post(url, {"action": "link"}).status_code == 403

    def test_owners_cannot_restore_or_mint_owners(self, client):
        organiser, me = make_organiser()
        client.force_login(me)
        url = reverse("organisers:people", args=[organiser.slug])
        client.post(url, {"action": "link", "role": "owner"})
        assert AccessInvite.objects.get().role == "manager"
        client.post(url, {"action": "suspend"})
        organiser.refresh_from_db()
        assert organiser.is_active
        member = organiser.members.get()
        client.post(url, {"action": "remove", "member": member.pk})
        assert organiser.members.count() == 1  # the last owner stays

    def test_owners_remove_people_and_edit_details(self, client):
        organiser, me = make_organiser()
        other, _ = make_organiser("Rival Club")
        manager = OrganiserMember.objects.create(
            organiser=organiser, user=make_user(), role="manager"
        )
        client.force_login(me)
        url = reverse("organisers:people", args=[organiser.slug])

        theirs = other.members.get()
        assert client.post(url, {"action": "remove", "member": theirs.pk}).status_code == 404
        client.post(url, {"action": "remove", "member": "nonsense"})
        assert other.members.count() == 1
        client.post(url, {"action": "remove", "member": manager.pk})
        assert not organises(manager.user, organiser)

        data = {"action": "save", "name": "", "whatsapp": "123", "email": "nope"}
        assert client.post(url, data).status_code == 200
        organiser.refresh_from_db()
        assert organiser.name == "Smash Club"
        data |= {"name": "Smash Co", "whatsapp": "9876543210", "email": "new@smash.test"}
        assert client.post(url, data).status_code == 302
        organiser.refresh_from_db()
        assert (organiser.name, organiser.email) == ("Smash Co", "new@smash.test")


def test_admin_adds_an_organiser(client):
    url = reverse("organisers:index")
    client.force_login(make_user())
    assert client.get(url).status_code == 403
    client.force_login(make_user(is_staff=True))
    data = {"name": "Smash Club", "whatsapp": "+91 98765 43210", "email": "a@b.test"}
    page = client.post(url, data, follow=True)
    organiser = Organiser.objects.get()
    assert organiser.whatsapp == "919876543210"
    assert organiser.invites.get().token in page.content.decode()


def test_an_organisers_public_page(client):
    organiser, _ = make_organiser()
    shown, _ = event(organiser, "Smash Open")
    draft, _ = event(organiser, "Smash Secret")
    other, _ = event(make_organiser("Rival Club")[0], "Rival Cup")
    Tournament.objects.filter(pk__in=[shown.pk, other.pk]).update(is_public=True)
    Tournament.objects.filter(pk=draft.pk).update(is_public=True, status="draft")
    url = reverse("organisers:public", args=[organiser.slug])

    page = client.get(url).content.decode()
    assert "Smash Open" in page
    assert "Smash Secret" not in page
    assert "Rival Cup" not in page
    assert organiser.email not in page
    assert url in client.get(reverse("tournaments:overview", args=[shown.slug])).content.decode()

    Organiser.objects.filter(pk=organiser.pk).update(is_active=False)
    assert client.get(url).status_code == 404
