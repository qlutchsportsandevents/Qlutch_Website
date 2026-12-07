from __future__ import annotations

import pytest

from matches.models import Match
from matches.tests.factories import make_group, make_team, make_tournament
from stats.models import TeamStanding
from tournaments.champions import champion_team, recent_champions
from tournaments.models import Stage, Tournament

pytestmark = pytest.mark.django_db


def finished(t: Tournament) -> Tournament:
    t.status = Tournament.Status.COMPLETED
    t.save()
    return t


def final_match(t, a, b, *, winner=None, status=Match.Status.COMPLETED):
    stage = Stage.objects.create(tournament=t, kind=Stage.Kind.FINAL, name="Final", order=9)
    return Match.objects.create(
        tournament=t, stage=stage, team_a=a, team_b=b, winner=winner, status=status
    )


def standings(group, *teams):
    for pos, team in enumerate(teams, start=1):
        TeamStanding.objects.create(group=group, team=team, position=pos)


class TestChampionTeam:
    def test_the_final_winner_wins(self):
        a, _ = make_team("Avadi", 3)
        b, _ = make_team("Besant", 3)
        t = make_tournament()
        standings(make_group(t, [a, b]), a, b)
        final_match(t, a, b, winner=b)
        assert champion_team(finished(t)) == b

    def test_an_unplayed_final_has_no_champion(self):
        a, _ = make_team("Avadi", 3)
        b, _ = make_team("Besant", 3)
        t = make_tournament()
        final_match(t, a, b, status=Match.Status.SCHEDULED)
        assert champion_team(finished(t)) is None

    def test_a_plain_league_is_won_by_the_top_of_the_table(self):
        a, _ = make_team("Avadi", 3)
        b, _ = make_team("Besant", 3)
        t = make_tournament()
        standings(make_group(t, [a, b]), b, a)
        assert champion_team(finished(t)) == b

    def test_groups_without_a_final_have_no_champion(self):
        a, _ = make_team("Avadi", 3)
        b, _ = make_team("Besant", 3)
        t = make_tournament()
        standings(make_group(t, [a], "A"), a)
        standings(make_group(t, [b], "B"), b)
        assert champion_team(finished(t)) is None

    def test_only_finished_tournaments_have_a_champion(self):
        a, _ = make_team("Avadi", 3)
        t = make_tournament()
        standings(make_group(t, [a]), a)
        assert champion_team(t) is None


def test_recent_champions_skip_private_and_unresolved():
    a, _ = make_team("Avadi", 3)
    shown = make_tournament("Shown Cup")
    standings(make_group(shown, [a]), a)
    hidden = make_tournament("Hidden Cup")
    hidden.is_public = False
    standings(make_group(hidden, [a]), a)
    finished(shown), finished(hidden), finished(make_tournament("Empty Cup"))
    assert [(c.tournament.name, c.team) for c in recent_champions()] == [("Shown Cup", a)]
