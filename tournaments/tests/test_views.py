"""Staff tournament pages and the public tournament page, through the HTTP layer."""

from __future__ import annotations

import pytest
from django.urls import reverse

from accounts.models import User
from core.models import AuditLog
from matches.models import Match, ScorerAssignment
from matches.tests.factories import make_team, make_tournament, make_user
from tournaments import services as ts
from tournaments.models import Registration, Tournament, TournamentScorer

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff(client):
    user = make_user("staff@example.com", is_staff=True)
    client.force_login(user)
    return user


@pytest.fixture
def cup():
    t = make_tournament(overs_per_innings=2, players_per_side=3)
    t.status = Tournament.Status.REGISTRATION
    t.save()
    return t


def approved(t, n, by):
    teams = []
    for i in range(n):
        team, _ = make_team(f"Side {i + 1}", players=3)
        reg = ts.add_registration(t, team, by=by)
        ts.set_registration_status(reg, Registration.Status.APPROVED, by=by)
        teams.append(team)
    return teams


def rules_post(**overrides):
    """A valid rules form, from the model defaults."""
    from tournaments.forms import RulesForm

    form = RulesForm()
    data = {}
    for name, field in form.fields.items():
        value = form.get_initial_for_field(field, name)
        if isinstance(value, bool):
            if value:
                data[name] = "on"
        elif value is not None:
            data[name] = value
    return data | overrides


class TestAccess:
    def test_sign_in_first(self, client):
        response = client.get(reverse("staff:index"))
        assert response.status_code == 302
        assert reverse("login") in response["Location"]

    def test_staff_only(self, client):
        client.force_login(make_user("player@example.com"))
        assert client.get(reverse("staff:index")).status_code == 403


class TestTournament:
    def test_create_with_rules(self, client, staff):
        assert client.get(reverse("staff:tournament_new")).status_code == 200
        data = rules_post(overs_per_innings=5) | {
            "name": "Monsoon Cup",
            "format": Tournament.Format.ROUND_ROBIN,
            "entry_fee": "1500",
            "is_public": "on",
        }
        response = client.post(reverse("staff:tournament_new"), data)
        t = Tournament.objects.get(name="Monsoon Cup")
        assert response["Location"] == reverse("staff:tournament", args=[t.slug])
        assert t.rules.overs_per_innings == 5
        assert AuditLog.objects.filter(action="create_tournament").exists()

    def test_invalid_rules_show_errors(self, client, staff):
        data = rules_post(super_over_overs=0) | {"name": "Bad", "format": "round_robin"}
        response = client.post(reverse("staff:tournament_new"), data | {"entry_fee": "0"})
        assert response.status_code == 200
        assert not Tournament.objects.filter(name="Bad").exists()

    def test_edit_and_status(self, client, staff, cup):
        url = reverse("staff:tournament_edit", args=[cup.slug])
        assert client.get(url).status_code == 200
        data = rules_post(overs_per_innings=8) | {
            "name": cup.name,
            "format": cup.format,
            "entry_fee": "0",
            "venue": "Cage 9",
        }
        client.post(url, data)
        cup.refresh_from_db()
        assert (cup.venue, cup.rules.overs_per_innings) == ("Cage 9", 8)
        assert AuditLog.objects.filter(action="edit_tournament").exists()

        status_url = reverse("staff:tournament_status", args=[cup.slug])
        client.post(status_url, {"status": "live"})
        cup.refresh_from_db()
        assert cup.status == "live"
        client.post(status_url, {"status": "nope"})
        cup.refresh_from_db()
        assert cup.status == "live"
        page = client.get(reverse("staff:tournament", args=[cup.slug]))
        assert page.status_code == 200
        assert client.get(reverse("staff:index")).status_code == 200


def test_index_counts_each_team_once(client, staff, cup):
    """Teams and matches are joined in one query: each team must count once, not per match."""
    approved(cup, 3, staff)
    ts.generate_fixtures(cup, ts.FixturePlan(), by=staff)
    t = client.get(reverse("staff:index")).context["tournaments"].get(pk=cup.pk)
    assert (t.teams, t.games) == (3, cup.matches.count())


class TestTeams:
    def test_enter_approve_pay_and_squad(self, client, staff, cup):
        team, squad = make_team("Vipers", players=4)
        url = reverse("staff:teams", args=[cup.slug])
        client.post(url, {"team": team.pk})
        reg = Registration.objects.get(tournament=cup, team=team)
        assert reg.squad.count() == 4
        assert client.get(url).status_code == 200

        action = reverse("staff:registration", args=[cup.slug, reg.pk])
        client.post(action, {"status": "approved"})
        client.post(action, {"payment": "paid"})
        reg.refresh_from_db()
        assert (reg.status, reg.payment_status, reg.paid_marked_by) == ("approved", "paid", staff)
        response = client.post(action, {"status": "bogus"}, follow=True)
        assert "available" in response.content.decode()

        squad_url = reverse("staff:squad", args=[cup.slug, reg.pk])
        assert client.get(squad_url).status_code == 200
        client.post(squad_url, {"players": [squad[0].pk, squad[1].pk]})
        assert reg.squad.count() == 2
        response = client.post(squad_url, {"players": ["x"]})
        assert response.status_code == 200
        assert reg.squad.count() == 2

    def test_full_tournament_message(self, client, staff, cup):
        cup.max_teams = 1
        cup.save()
        approved(cup, 1, staff)
        late, _ = make_team("Late", players=3)
        reg = ts.add_registration(cup, late, by=staff)
        response = client.post(
            reverse("staff:registration", args=[cup.slug, reg.pk]),
            {"status": "approved"},
            follow=True,
        )
        assert "already has 1 approved" in response.content.decode()


class TestFixtures:
    def test_make_fixtures_then_edit_one(self, client, staff, cup):
        teams = approved(cup, 4, staff)
        url = reverse("staff:fixtures", args=[cup.slug])
        assert client.get(url).status_code == 200
        client.post(
            url,
            {"qualifiers": "2", "first_match_at": "2026-12-20T18:00", "minutes_between": "30"},
        )
        assert cup.matches.count() == 7
        page = client.get(url).content.decode()
        assert "League #1" in page
        assert "No scorer" in page

        m = cup.matches.get(number=1)
        murl = reverse("staff:match", args=[m.pk])
        assert client.get(murl).status_code == 200
        spare = next(t for t in teams if t.pk not in (m.team_a_id, m.team_b_id))
        client.post(
            murl,
            {
                "team_a": spare.pk,
                "team_b": m.team_b_id,
                "scheduled_at": "2026-12-21T19:00",
                "venue": "Cage 2",
            },
        )
        m.refresh_from_db()
        assert (m.team_a_id, m.venue) == (spare.pk, "Cage 2")

        response = client.post(
            murl,
            {"team_a": spare.pk, "team_b": spare.pk, "scheduled_at": "", "venue": ""},
            follow=True,
        )
        assert "play itself" in response.content.decode()

    def test_bad_plan_is_explained(self, client, staff, cup):
        approved(cup, 3, staff)
        response = client.post(
            reverse("staff:fixtures", args=[cup.slug]), {"qualifiers": "4"}, follow=True
        )
        assert "Play-offs need" in response.content.decode()
        assert not cup.matches.exists()

    def test_swap_move_and_scorers(self, client, staff, cup):
        approved(cup, 3, staff)
        ts.generate_fixtures(cup, ts.FixturePlan(), by=staff)
        m = cup.matches.get(number=1)
        act = reverse("staff:match_action", args=[m.pk])
        a, b = m.team_a_id, m.team_b_id
        client.post(act, {"action": "swap"})
        m.refresh_from_db()
        assert (m.team_a_id, m.team_b_id) == (b, a)
        response = client.post(act, {"action": "down"})
        assert response["Location"] == reverse("staff:fixtures", args=[cup.slug])
        m.refresh_from_db()
        assert m.number == 2

        scorer = make_user("scorer@example.com")
        client.post(act, {"action": "add_scorer", "email": "scorer@example.com"})
        assignment = ScorerAssignment.objects.get(match=m, user=scorer)
        page = client.get(reverse("staff:match", args=[m.pk])).content.decode()
        assert "scorer@example.com" in page
        response = client.post(act, {"action": "add_scorer", "email": "x"}, follow=True)
        assert "Enter the scorer" in response.content.decode()
        response = client.post(
            act, {"action": "add_scorer", "email": "ghost@example.com"}, follow=True
        )
        assert "No account" in response.content.decode()
        client.post(act, {"action": "remove_scorer", "assignment": assignment.pk})
        assert not ScorerAssignment.objects.get(pk=assignment.pk).active

    def test_scorers_for_the_whole_tournament(self, client, staff, cup):
        approved(cup, 3, staff)
        ts.generate_fixtures(cup, ts.FixturePlan(), by=staff)
        act = reverse("staff:tournament_scorers", args=[cup.slug])
        home = reverse("staff:crew", args=[cup.slug])
        assert "Matches without a scorer" in client.get(home).content.decode()

        scorer = make_user("all@example.com")
        response = client.post(act, {"action": "add", "email": "ALL@example.com"})
        assert response["Location"] == home
        role = TournamentScorer.objects.get(tournament=cup, user=scorer, active=True)
        assert AuditLog.objects.filter(action="assign_tournament_scorer").exists()
        page = client.get(home).content.decode()
        assert "all@example.com" in page
        assert "Matches without a scorer" not in page
        fixtures = client.get(reverse("staff:fixtures", args=[cup.slug])).content.decode()
        assert "No scorer" not in fixtures
        m = cup.matches.first()
        match_page = client.get(reverse("staff:match", args=[m.pk])).content.decode()
        assert "all@example.com" in match_page
        assert "Whole tournament" in match_page

        response = client.post(act, {"action": "add", "email": "nope"}, follow=True)
        assert "Enter the scorer" in response.content.decode()
        response = client.post(act, {"action": "add", "email": "ghost@example.com"}, follow=True)
        assert "No account" in response.content.decode()

        client.post(act, {"action": "remove", "scorer": role.pk})
        role.refresh_from_db()
        assert not role.active
        assert "Matches without a scorer" in client.get(home).content.decode()

    def test_only_staff_give_tournament_scorers(self, client, cup):
        client.force_login(make_user())
        act = reverse("staff:tournament_scorers", args=[cup.slug])
        assert client.post(act, {"action": "add", "email": "x@example.com"}).status_code == 403
        assert client.get(act).status_code in (403, 405)

    def test_started_match_shows_no_edit_form(self, client, staff, cup):
        approved(cup, 2, staff)
        (m,) = ts.generate_fixtures(cup, ts.FixturePlan(), by=staff)
        Match.objects.filter(pk=m.pk).update(status=Match.Status.LIVE)
        page = client.get(reverse("staff:match", args=[m.pk])).content.decode()
        assert "Save fixture" not in page
        assert "has started" in page


class TestPublicPage:
    def test_fixtures_and_placeholders(self, client, cup):
        by = User.objects.create_user("s@example.com", is_staff=True)
        approved(cup, 3, by)
        ts.generate_fixtures(cup, ts.FixturePlan(qualifiers=2), by=by)
        page = client.get(reverse("tournaments:overview", args=[cup.slug])).content.decode()
        assert "League #1" in page
        assert "Final" in page
        assert "Side 1" in page

    def test_drafts_and_private_are_hidden_except_from_staff(self, client, cup):
        url = reverse("tournaments:overview", args=[cup.slug])
        for change in ({"status": Tournament.Status.DRAFT}, {"is_public": False}):
            Tournament.objects.filter(pk=cup.pk).update(**change)
            assert client.get(url).status_code == 404
        client.force_login(make_user("boss@example.com", is_staff=True))
        assert "Staff preview" in client.get(url).content.decode()

    def test_home_lists_tournaments_and_staff_link(self, client, cup):
        page = client.get(reverse("core:home")).content.decode()
        assert reverse("tournaments:overview", args=[cup.slug]) in page
        assert reverse("staff:index") not in page
        client.force_login(make_user("boss@example.com", is_staff=True))
        assert reverse("staff:index") in client.get(reverse("core:home")).content.decode()


def test_staff_seed_the_draw(client, staff, cup):
    cup.format = Tournament.Format.KNOCKOUT
    cup.save()
    teams = approved(cup, 6, staff)
    url = reverse("staff:fixtures", args=[cup.slug])
    form = client.get(url).context["form"]
    assert list(form.fields)[:4] == ["seed_1", "seed_2", "seed_3", "draw_at_random"]
    twice = client.post(url, {"seed_1": teams[5].pk, "seed_2": teams[5].pk})
    assert twice.context["form"].errors
    assert not cup.matches.exists()
    client.post(url, {"seed_1": teams[5].pk, "seed_2": teams[3].pk, "draw_at_random": "on"})
    byes = cup.matches.filter(code__startswith="SF").order_by("code")
    assert [m.team_a_id for m in byes] == [teams[5].pk, teams[3].pk]
    first = cup.matches.filter(code__startswith="QF")
    drawn = {team for m in first for team in (m.team_a_id, m.team_b_id)}
    assert drawn == {teams[i].pk for i in (0, 1, 2, 4)}


@pytest.mark.parametrize(
    ("fmt", "teams", "post", "made"),
    [
        # Two groups of two play one match each, then the final.
        (Tournament.Format.GROUPS_KNOCKOUT, 4, {"groups": "2", "qualifiers": "1"}, 3),
        (Tournament.Format.KNOCKOUT, 4, {"third_place": "on"}, 4),
    ],
)
def test_each_format_has_its_own_form(client, staff, cup, fmt, teams, post, made):
    cup.format = fmt
    cup.save()
    approved(cup, teams, staff)
    url = reverse("staff:fixtures", args=[cup.slug])
    form = client.get(url).context["form"]
    assert ("groups" in form.fields) == (fmt == Tournament.Format.GROUPS_KNOCKOUT)
    client.post(url, post)
    assert cup.matches.count() == made
