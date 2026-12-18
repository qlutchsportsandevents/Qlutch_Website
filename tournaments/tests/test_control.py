"""The staff tournament page: sectors before publishing, race control after."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.contrib.auth.models import Group as AuthGroup
from django.urls import reverse
from django.utils import timezone

from core.permissions import ADMIN_GROUP, is_admin
from matches.models import Match, ScorerAssignment
from matches.tests.factories import (
    make_match,
    make_team,
    make_tournament,
    make_user,
    register,
    start,
)
from tournaments import services as ts
from tournaments.control import control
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
    t.max_teams = 4
    t.entry_fee = 500
    t.save()
    return t  # a draft, as staff make it


def enter(t, n, by, *, approve=True):
    regs = []
    for _ in range(n):
        team, _ = make_team(f"Side {len(regs) + t.registrations.count() + 1}", players=3)
        reg = ts.add_registration(t, team, by=by)
        if approve:
            ts.set_registration_status(reg, Registration.Status.APPROVED, by=by)
        regs.append(reg)
    return regs


def sector(ctl, key):
    return next(s for s in ctl.sectors if s.key == key)


class TestSectors:
    def test_a_new_tournament_asks_for_teams(self, cup):
        ctl = control(cup)
        assert ctl.mode == "setup"
        assert ctl.next.key == "teams"
        assert ctl.next.headline == "Add 4 teams"
        assert ctl.position == 2

    def test_no_limit_asks_for_two(self, cup, staff):
        cup.max_teams = None
        cup.save()
        assert control(cup).next.headline == "Add 2 teams"
        enter(cup, 1, staff)
        assert control(cup).next.headline == "Add 1 more team"

    def test_waiting_teams_come_first_then_places(self, cup, staff):
        enter(cup, 2, staff)
        enter(cup, 1, staff, approve=False)
        assert control(cup).next.headline == "Approve 1 team"
        assert "2 haven't paid" in control(cup).next.detail
        Registration.objects.filter(status=Registration.Status.PENDING).update(
            status=Registration.Status.APPROVED
        )
        assert control(cup).next.headline == "Add 1 more team"

    def test_full_then_fixtures_then_crew_then_publish(self, cup, staff):
        enter(cup, 4, staff)
        assert control(cup).next.key == "fixtures"
        ts.generate_fixtures(cup, ts.FixturePlan(), by=staff)
        ctl = control(cup)
        assert ctl.next.key == "crew"
        assert sector(ctl, "crew").summary == f"{cup.matches.count()} without a scorer"
        TournamentScorer.objects.create(tournament=cup, user=make_user())
        assert control(cup).next.key == "publish"

    def test_per_match_scorers_count_too(self, cup, staff):
        enter(cup, 4, staff)
        ts.generate_fixtures(cup, ts.FixturePlan(), by=staff)
        for m in cup.matches.all():
            ScorerAssignment.objects.create(match=m, user=make_user())
        assert sector(control(cup), "crew").done


class TestRaceControl:
    def test_published_tournament_shows_flags_worst_first(self, cup, staff):
        enter(cup, 3, staff)
        enter(cup, 1, staff, approve=False)
        ts.publish(cup, by=staff)
        ctl = control(cup)
        assert ctl.mode == "control"
        titles = [f.title for f in ctl.flags]
        assert titles == [
            "No scorers yet",
            "1 team waiting for approval",
            "3 teams haven't paid",
            "Fixtures not made",
        ]

    def test_matches_without_scorer_are_red(self, cup, staff):
        enter(cup, 4, staff)
        ts.generate_fixtures(cup, ts.FixturePlan(), by=staff)
        ts.publish(cup, by=staff)
        flag = control(cup).flags[0]
        assert (flag.level, flag.action) == ("red", "Add")
        assert flag.url == reverse("staff:crew", args=[cup.slug])

    def test_all_clear_and_today(self, cup, staff):
        cup.entry_fee = 0
        cup.save()
        enter(cup, 4, staff)
        ts.generate_fixtures(cup, ts.FixturePlan(), by=staff)
        TournamentScorer.objects.create(tournament=cup, user=make_user())
        ts.publish(cup, by=staff)
        first = cup.matches.order_by("number").first()
        first.scheduled_at = timezone.now() + timedelta(minutes=5)
        first.save()
        ctl = control(cup)
        assert [f.level for f in ctl.flags] == ["done"]
        assert ctl.today == [first]
        assert ctl.next_match is None

    def test_next_match_when_nothing_today(self, cup, staff):
        enter(cup, 4, staff)
        ts.generate_fixtures(cup, ts.FixturePlan(), by=staff)
        ts.publish(cup, by=staff)
        cup.matches.update(scheduled_at=timezone.now() + timedelta(days=3))
        ctl = control(cup)
        assert ctl.today == []
        assert ctl.next_match == cup.matches.order_by("number").first()

    def test_closed_tournament(self, cup, staff):
        cup.status = Tournament.Status.COMPLETED
        cup.save()
        assert [f.title for f in control(cup).flags] == ["Finished and closed"]


class TestPublishAndLive:
    def test_publish_opens_entries_and_unpublish_hides(self, client, staff, cup):
        cup.is_public = False
        cup.save()
        url = reverse("staff:tournament_publish", args=[cup.slug])
        client.post(url, {"action": "publish"})
        cup.refresh_from_db()
        assert (cup.status, cup.is_public) == (Tournament.Status.REGISTRATION, True)
        client.post(url, {"action": "unpublish"})
        cup.refresh_from_db()
        assert cup.status == Tournament.Status.DRAFT

    def test_first_toss_takes_the_tournament_live(self, staff):
        t = make_tournament(overs_per_innings=1, players_per_side=3)
        ts.publish(t, by=staff)
        a, b = make_team("Avengers", players=3), make_team("Blasters", players=3)
        register(t, *a), register(t, *b)
        m = make_match(a, b, tournament=t, number=1)
        start(m, a[0])
        t.refresh_from_db()
        assert t.status == Tournament.Status.LIVE

    def test_cannot_unpublish_once_a_match_started(self, client, staff):
        t = make_tournament(overs_per_innings=1, players_per_side=3)
        ts.publish(t, by=staff)
        a, b = make_team("Avengers", players=3), make_team("Blasters", players=3)
        register(t, *a), register(t, *b)
        start(make_match(a, b, tournament=t, number=1), a[0])
        response = client.post(
            reverse("staff:tournament_publish", args=[t.slug]), {"action": "unpublish"}, follow=True
        )
        assert "stays published" in response.content.decode()
        t.refresh_from_db()
        assert t.status == Tournament.Status.LIVE


class TestPages:
    def test_setup_page_leads_with_the_next_sector(self, client, staff, cup):
        page = client.get(reverse("staff:tournament", args=[cup.slug])).content.decode()
        assert "Next · sector 2 of 6" in page
        assert "Add 4 teams" in page
        assert "Not published" in page

    def test_control_page_lists_flags_and_today(self, client, staff, cup):
        enter(cup, 4, staff)
        ts.generate_fixtures(cup, ts.FixturePlan(), by=staff)
        ts.publish(cup, by=staff)
        cup.matches.update(scheduled_at=timezone.now())
        page = client.get(reverse("staff:tournament", args=[cup.slug])).content.decode()
        assert "Entries open" in page
        assert "without a scorer" in page
        assert "Start scoring" in page

    def test_every_tab_renders(self, client, staff, cup):
        for name in ("tournament", "teams", "fixtures", "crew", "awards", "tournament_edit"):
            response = client.get(reverse(f"staff:{name}", args=[cup.slug]))
            assert response.status_code == 200, name
            assert 'aria-current="page"' in response.content.decode(), name

    def test_new_tournament_form_folds_away_the_advanced_rules(self, client, staff):
        page = client.get(reverse("staff:tournament_new")).content.decode()
        assert page.index("Overs per innings") < page.index("Advanced rules")
        assert page.index("Advanced rules") < page.index("Wide runs")


class TestTeamsAndCrew:
    def test_staff_make_a_team_on_the_spot(self, client, staff, cup):
        captain = make_user("cap@example.com")
        url = reverse("staff:teams", args=[cup.slug])
        client.post(
            url, {"action": "create", "name": "Night Owls", "captain_email": "cap@example.com"}
        )
        reg = cup.registrations.get(team__name="Night Owls")
        assert reg.status == Registration.Status.APPROVED
        assert reg.team.memberships.get().player.user == captain

        client.post(url, {"action": "create", "name": "Empty Nest", "captain_email": ""})
        assert not cup.registrations.get(team__name="Empty Nest").team.memberships.exists()
        response = client.post(url, {"action": "create", "name": "night owls"}, follow=True)
        assert "already a team" in response.content.decode()

    def test_add_and_remove_an_admin(self, client, staff, cup):
        helper = make_user("helper@example.com")
        url = reverse("staff:admin_action", args=[cup.slug])
        response = client.post(url, {"action": "add", "email": "helper@example.com"})
        assert response["Location"] == reverse("staff:crew", args=[cup.slug])
        assert is_admin(helper)
        crew = client.get(reverse("staff:crew", args=[cup.slug])).content.decode()
        assert "helper@example.com" in crew
        client.post(url, {"action": "remove", "user": helper.pk})
        assert not is_admin(helper)
        response = client.post(url, {"action": "remove", "user": staff.pk}, follow=True)
        assert "remove yourself" in response.content.decode()

    def test_only_admins_reach_crew(self, client, cup):
        client.force_login(make_user())
        assert client.get(reverse("staff:crew", args=[cup.slug])).status_code == 403
        url = reverse("staff:admin_action", args=[cup.slug])
        assert client.post(url, {"action": "add", "email": "x@example.com"}).status_code == 403
        assert not AuthGroup.objects.filter(name=ADMIN_GROUP, user__email="x@example.com").exists()


def test_scorer_list_leaves_out_imported_matches(client, staff):
    t = make_tournament()
    a, b = make_team("Avengers", players=3), make_team("Blasters", players=3)
    Match.objects.create(
        tournament=t,
        team_a=a[0],
        team_b=b[0],
        status=Match.Status.COMPLETED,
        imported_scores={"a": {"runs": 1, "wickets": 0, "balls": 6}},
    )
    playable = Match.objects.create(tournament=t, team_a=a[0], team_b=b[0])
    response = client.get(reverse("scorer:matches"))
    shown = [*response.context["live"], *response.context["done"]]
    assert shown == [playable]


class TestSpinTournaments:
    @pytest.fixture
    def groups_cup(self, cup):
        cup.format = Tournament.Format.GROUPS_KNOCKOUT
        cup.save()
        return cup

    def test_publish_comes_before_fixtures(self, groups_cup):
        """Captains can only spin once it's published, and fixtures need their groups."""
        keys = [s.key for s in control(groups_cup).sectors]
        assert keys == ["setup", "crew", "publish", "teams", "fixtures", "finish"]
        groups_cup.captains_spin = False
        keys = [s.key for s in control(groups_cup).sectors]
        assert keys == ["setup", "teams", "fixtures", "crew", "publish", "finish"]

    def test_flag_for_captains_still_to_spin(self, groups_cup, staff):
        ts.publish(groups_cup, by=staff)
        regs = [register(groups_cup, *make_team(f"Team {i}", players=2)) for i in range(3)]
        ts.spin_group(regs[0], by=staff)
        ts.move_group(regs[0], "A", by=staff)
        flag = next(f for f in control(groups_cup).flags if "spin" in f.title)
        assert flag.title == "2 captains still to spin"
        assert flag.detail == "Group A 1 of 2 · Group B 0 of 2"
