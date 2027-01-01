"""The group spin: captains draw Group A or B, and the fixtures follow."""

from __future__ import annotations

from html import unescape

import pytest
from django.urls import reverse

from core.models import AuditLog
from matches.models import Match
from matches.tests.factories import make_team, make_tournament, make_user
from teams.models import TeamMembership
from tournaments import services as ts
from tournaments.models import Group, Registration, Tournament

pytestmark = pytest.mark.django_db

JSON = {"HTTP_ACCEPT": "application/json"}


@pytest.fixture
def staff():
    return make_user("staff@example.com", is_staff=True)


@pytest.fixture
def cup():
    t = make_tournament(overs_per_innings=1, players_per_side=3)
    t.format = Tournament.Format.GROUPS_KNOCKOUT
    t.status = Tournament.Status.REGISTRATION
    t.max_teams = 8
    t.save()
    return t


def enter(t, n, *, approve=True):
    regs = []
    for i in range(n):
        team, squad = make_team(f"Team {chr(65 + i)}", players=3)
        reg = Registration.objects.create(
            tournament=t,
            team=team,
            status=Registration.Status.APPROVED if approve else Registration.Status.PENDING,
        )
        reg.squad.set(squad)
        reg.captain = squad[0].user
        regs.append(reg)
    return regs


def put(reg, group):
    Registration.objects.filter(pk=reg.pk).update(drawn_group=group)


class TestSpin:
    def test_groups_come_out_even(self, cup, staff):
        for reg in enter(cup, 8):
            ts.spin_group(reg, by=staff)
        assert [len(g.entries) for g in ts.group_draw(cup).groups] == [4, 4]

    def test_one_spin_per_team(self, cup, staff):
        reg = enter(cup, 1)[0]
        first = ts.spin_group(reg, by=staff).drawn_group
        assert {ts.spin_group(reg, by=staff).drawn_group for _ in range(20)} == {first}
        assert AuditLog.objects.filter(action="spin_group").count() == 1

    def test_every_open_place_has_the_same_chance(self, cup, monkeypatch):
        regs = enter(cup, 5)
        for reg, group in zip(regs, "AAAB", strict=False):
            put(reg, group)
        offered = []
        monkeypatch.setattr(ts.secrets, "choice", lambda p: offered.extend(p) or p[0])
        ts.spin_group(regs[4], by=None)
        assert offered == ["A", "B", "B", "B"]

    def test_last_place_is_the_only_choice(self, cup, staff):
        regs = enter(cup, 5)
        for reg in regs[:4]:
            put(reg, "A")
        assert ts.spin_group(regs[4], by=staff).drawn_group == "B"

    def test_places_without_a_team_limit(self, cup):
        Tournament.objects.filter(pk=cup.pk).update(max_teams=None)
        cup.refresh_from_db()
        enter(cup, 5)
        assert [g.places for g in ts.group_draw(cup).groups] == [3, 3]

    def test_who_cannot_spin(self, cup, staff):
        pending = enter(cup, 1, approve=False)[0]
        with pytest.raises(ts.TournamentServiceError) as e:
            ts.spin_group(pending, by=staff)
        assert e.value.code == ts.SPIN_CLOSED

    @pytest.mark.parametrize(
        "change",
        [
            {"status": Tournament.Status.DRAFT},
            {"status": Tournament.Status.COMPLETED},
            {"captains_spin": False},
            {"format": Tournament.Format.ROUND_ROBIN},
        ],
    )
    def test_closed(self, cup, staff, change):
        reg = enter(cup, 1)[0]
        assert ts.to_spin([reg.team]) == [reg]
        Tournament.objects.filter(pk=cup.pk).update(**change)
        with pytest.raises(ts.TournamentServiceError) as e:
            ts.spin_group(reg, by=staff)
        assert e.value.code == ts.SPIN_CLOSED
        assert ts.to_spin([reg.team]) == []

    def test_withdrawing_gives_the_place_back(self, cup, staff):
        reg = enter(cup, 1)[0]
        ts.spin_group(reg, by=staff)
        ts.set_registration_status(reg, Registration.Status.WITHDRAWN, by=staff)
        reg.refresh_from_db()
        assert reg.drawn_group == ""


class TestFixturesFromTheSpin:
    plan = ts.FixturePlan(groups=2, qualifiers=2)

    def members(self, t):
        return {
            g.name: set(g.teams.values_list("pk", flat=True))
            for g in Group.objects.filter(stage__tournament=t)
        }

    def test_fixtures_use_the_spun_groups(self, cup, staff):
        regs = enter(cup, 8)
        for reg, group in zip(regs, "BBAABABA", strict=True):
            put(reg, group)
        matches = ts.generate_fixtures(cup, self.plan, by=staff)
        want = {
            g: {r.team_id for r, d in zip(regs, "BBAABABA", strict=True) if d == g} for g in "AB"
        }
        assert self.members(cup) == want
        for m in matches:
            if m.group_id:
                assert {m.team_a_id, m.team_b_id} <= want[m.group.name]
        assert [(m.team_a_source, m.team_b_source) for m in matches if m.code.startswith("SF")] == [
            ("A1", "B2"),
            ("B1", "A2"),
        ]

    def test_unspun_teams_are_drawn_evenly(self, cup, staff):
        regs = enter(cup, 7)
        for reg in regs[:3]:
            put(reg, "A")
        ts.generate_fixtures(cup, self.plan, by=staff)
        groups = self.members(cup)
        assert {r.team_id for r in regs[:3]} <= groups["A"]
        assert sorted(len(g) for g in groups.values()) == [3, 4]
        assert not ts.group_draw(cup).waiting

    def test_uneven_groups_are_refused_until_staff_move_a_team(self, cup, staff):
        regs = enter(cup, 4)
        for reg, group in zip(regs, "AAAB", strict=True):
            put(reg, group)
        with pytest.raises(ts.TournamentServiceError) as e:
            ts.generate_fixtures(cup, self.plan, by=staff)
        assert e.value.code == ts.GROUPS_UNEVEN
        ts.move_group(regs[0], "B", by=staff)
        assert ts.generate_fixtures(cup, self.plan, by=staff)

    def test_four_groups_need_the_spin_off(self, cup, staff):
        for reg in enter(cup, 8):
            ts.spin_group(reg, by=staff)
        four = ts.FixturePlan(groups=4, qualifiers=1)
        with pytest.raises(ts.TournamentServiceError) as e:
            ts.generate_fixtures(cup, four, by=staff)
        assert e.value.code == ts.BAD_FORMAT_OPTIONS
        Tournament.objects.filter(pk=cup.pk).update(captains_spin=False)
        ts.generate_fixtures(cup, four, by=staff)
        assert sorted(self.members(cup)) == ["A", "B", "C", "D"]

    def test_spin_and_moves_close(self, cup, staff):
        regs = enter(cup, 5)
        for reg, group in zip(regs[:4], "ABAB", strict=True):  # four spins can all land on A
            ts.move_group(ts.spin_group(reg, by=staff), group, by=staff)
        matches = ts.generate_fixtures(cup, self.plan, by=staff)
        late_team, _ = make_team("Late", players=3)
        late = Registration.objects.create(tournament=cup, team=late_team, status="approved")
        with pytest.raises(ts.TournamentServiceError):
            ts.spin_group(late, by=staff)
        Match.objects.filter(pk=matches[0].pk).update(status=Match.Status.LIVE)
        with pytest.raises(ts.TournamentServiceError):
            ts.move_group(regs[0], "A", by=staff)


class TestCaptainPages:
    def test_spin_from_the_page(self, client, cup):
        reg = enter(cup, 2)[0]
        client.force_login(reg.captain)
        url = reverse("tournaments:spin", args=[cup.slug])
        for page in (
            reverse("accounts:me"),
            reverse("teams:manage", args=[reg.team.slug]),
            reverse("tournaments:overview", args=[cup.slug]),
        ):
            assert f"{url}?team={reg.team_id}" in client.get(page).content.decode()
        assert "Bowl it" in client.get(url).content.decode()

        data = client.post(url, {"team": reg.team_id}, **JSON).json()
        reg.refresh_from_db()
        assert data["group"] == reg.drawn_group != ""
        assert reg.team.name in data["groups"]
        assert client.post(url, {"team": reg.team_id}, **JSON).json()["group"] == data["group"]

        page = client.get(url).content.decode()
        assert f"You're in Group {reg.drawn_group}." in page
        assert "Bowl it" not in page
        manage = client.get(reverse("teams:manage", args=[reg.team.slug])).content.decode()
        assert f"Group {reg.drawn_group}" in manage

    def test_without_the_script(self, client, cup):
        reg = enter(cup, 1)[0]
        client.force_login(reg.captain)
        response = client.post(
            reverse("tournaments:spin", args=[cup.slug]), {"team": reg.team_id}, follow=True
        )
        assert "You're in Group" in response.content.decode()

    def test_only_the_captain_of_that_team(self, client, cup):
        mine, theirs = enter(cup, 2)
        url = reverse("tournaments:spin", args=[cup.slug])
        assert client.post(url, {"team": mine.team_id}).status_code == 302  # sign in first
        teammate = mine.team.memberships.filter(role=TeamMembership.Role.PLAYER).first()
        for user, team in (
            (mine.captain, theirs.team_id),
            (teammate.player.user, mine.team_id),
        ):
            client.force_login(user)
            assert client.post(url, {"team": team}, **JSON).status_code == 403
        assert not Registration.objects.exclude(drawn_group="").exists()

    def test_team_names_are_escaped(self, client, cup):
        reg, other = enter(cup, 2)
        other.team.name = "<script>x</script>"
        other.team.save()
        put(reg, "A")
        put(other, "A")
        client.force_login(reg.captain)
        data = client.post(
            reverse("tournaments:spin", args=[cup.slug]), {"team": reg.team_id}, **JSON
        ).json()
        assert "<script>" not in data["groups"] + data["result"]


class TestStaffPages:
    def test_spin_for_a_team_and_move_it(self, client, cup, staff):
        reg = enter(cup, 1)[0]
        client.force_login(staff)
        teams = reverse("staff:teams", args=[cup.slug])
        assert 'value="spin"' in client.get(teams).content.decode()
        action = reverse("staff:registration", args=[cup.slug, reg.pk])
        client.post(action, {"group": "spin"})
        reg.refresh_from_db()
        other = "B" if reg.drawn_group == "A" else "A"
        assert f"Move to {other}" in client.get(teams).content.decode()
        client.post(action, {"group": other})
        reg.refresh_from_db()
        assert reg.drawn_group == other
        page = client.post(action, {"group": "Z"}, follow=True).content.decode()
        assert "available" in page

    def test_fixtures_page_says_who_has_not_spun(self, client, cup, staff):
        regs = enter(cup, 4)
        client.force_login(staff)
        url = reverse("staff:fixtures", args=[cup.slug])
        assert "No captain has spun" in client.get(url).content.decode()
        put(regs[0], "A")
        assert "3 captains haven't spun yet" in unescape(client.get(url).content.decode())
