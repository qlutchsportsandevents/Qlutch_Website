"""Caches must be rebuildable from the ball log alone."""

from io import StringIO

import pytest
from django.core.management import call_command
from django.forms.models import model_to_dict

from matches import services
from matches.models import Ball, Innings, Match
from matches.tests.factories import Scorer, make_match, start
from stats.models import InningsSummary, PlayerMatchStats, TeamStanding
from stats.services import table_record

pytestmark = pytest.mark.django_db


def snapshot():
    """Every cached row as plain data, ignoring primary keys (rebuilt rows get new ones)."""

    def rows(qs, *order):
        return [
            {k: v for k, v in model_to_dict(r).items() if k not in ("id", "innings")}
            for r in qs.order_by(*order)
        ]

    return {
        "innings": rows(Innings.objects, "match", "number"),
        "summaries": rows(InningsSummary.objects, "innings__match", "innings__number"),
        "players": rows(PlayerMatchStats.objects, "match", "player"),
        "table": rows(TeamStanding.objects, "group", "position"),
        "matches": [
            (m.pk, m.status, m.result_type, m.winner_id, m.result_text)
            for m in Match.objects.order_by("pk")
        ],
        "marks": list(Ball.objects.order_by("match", "seq").values_list("mark", "over_number")),
    }


@pytest.fixture
def played(league):
    tournament, group, teams = league
    m1 = start(make_match(teams[0], teams[1], tournament=tournament, group=group), teams[0][0])
    s = Scorer(m1)
    s.six()
    s.wide()
    s.dots(5)
    s.four()
    s.out()
    s.ball(1)
    s.four()
    m2 = start(make_match(teams[1], teams[2], tournament=tournament, group=group), teams[2][0])
    s = Scorer(m2)
    s.ball(2)
    s.dots(5)
    s.ball(1)
    return group


def test_rebuild_from_scratch_matches_incremental_caches(played):
    before = snapshot()
    assert before["table"]
    InningsSummary.objects.all().delete()
    Innings.objects.all().delete()
    PlayerMatchStats.objects.all().delete()
    TeamStanding.objects.all().delete()
    Ball.objects.update(mark="", over_number=None)
    out = StringIO()
    call_command("rebuild_stats", stdout=out)
    assert snapshot() == before
    assert "Rebuilt 2 matches and 1 tables" in out.getvalue()


def test_rebuild_one_match(played):
    match = Match.objects.order_by("pk").first()
    before = snapshot()
    PlayerMatchStats.objects.filter(match=match).delete()
    out = StringIO()
    call_command("rebuild_stats", match=match.pk, stdout=out)
    assert snapshot() == before
    assert "Rebuilt 1 matches and 1 tables" in out.getvalue()


def test_mvp_uses_the_tournament_weights(played, league):
    tournament = league[0]
    tournament.rules.mvp_weights = {"run": "2"}
    tournament.rules.save()
    match = Match.objects.order_by("pk").first()
    opener = {"match": match, "batting_position": 1, "team": match.team_a}
    before = PlayerMatchStats.objects.get(**opener)
    call_command("rebuild_stats", match=match.pk, stdout=StringIO())
    after = PlayerMatchStats.objects.get(**opener)  # rows are recreated, so look it up again
    assert after.mvp_points == before.mvp_points + before.runs


def test_unfinished_match_has_no_table_record(league):
    tournament, group, teams = league
    m = start(make_match(teams[0], teams[1], tournament=tournament, group=group), teams[0][0])
    Scorer(m).ball(1)
    assert table_record(m) is None


def test_a_team_missing_from_the_group_list_still_gets_a_row(league):
    tournament, group, teams = league
    group.groupteam_set.filter(team=teams[2][0]).delete()
    m = start(make_match(teams[1], teams[2], tournament=tournament, group=group), teams[2][0])
    services.abandon_match(m, by=None)
    assert TeamStanding.objects.filter(group=group, team=teams[2][0], no_result=1).exists()
