from __future__ import annotations

from decimal import Decimal

import pytest
from django.core.management import call_command
from django.urls import reverse

from matches.models import Match
from stats.services import rebuild_standings
from tournaments.champions import champion_team
from tournaments.models import Group, Tournament
from tournaments.tables import points_tables

pytestmark = pytest.mark.django_db

NAME = "Qlutch Champions Trophy Season 1"


def table(name: str) -> list[tuple[str, int, Decimal]]:
    t = Tournament.objects.get(name=NAME)
    found = next(x for x in points_tables(t) if x.name == name)
    return [(r.team, r.points, r.nrr) for r in found.rows]


def test_imports_the_whole_tournament():
    call_command("import_season1")
    t = Tournament.objects.get(name=NAME)
    assert t.status == Tournament.Status.COMPLETED
    assert t.matches.count() == 15
    assert t.registrations.count() == 8
    assert champion_team(t).name == "Chengalpattu Street CRICKETERS"
    final = t.matches.get(code="F")
    assert final.result_text == "Chengalpattu Street CRICKETERS won by 32 runs"
    assert final.imported_innings[1] == {
        "team": "Tornadoz",
        "score": "43/5",
        "overs": "5.1",
        "winner": False,
    }


def test_group_tables_match_who_reached_the_semis():
    call_command("import_season1")
    assert table("Group A") == [
        ("RETIRED VI", 4, Decimal("3.560")),
        ("CricIT Super Kings", 4, Decimal("1.710")),
        ("Og titans", 4, Decimal("-0.437")),
        ("TopGun Falcons", 0, Decimal("-4.602")),
    ]
    assert [row[0] for row in table("Group B")] == [
        "Chengalpattu Street CRICKETERS",
        "Tornadoz",
        "Black Knights",
        "KVI Maindans",
    ]


def test_tables_survive_a_rebuild_from_the_ball_log():
    call_command("import_season1")
    before = table("Group B")
    for group in Group.objects.filter(stage__tournament__name=NAME):
        rebuild_standings(group)
    assert table("Group B") == before


def test_running_it_again_changes_nothing():
    call_command("import_season1")
    call_command("import_season1")
    assert Tournament.objects.filter(name=NAME).count() == 1
    assert Match.objects.filter(tournament__name=NAME).count() == 15


def test_match_page_shows_the_imported_scores(client):
    call_command("import_season1")
    final = Match.objects.get(tournament__name=NAME, code="F")
    html = client.get(reverse("public:live", args=[final.pk])).content.decode()
    assert "Chengalpattu Street CRICKETERS won by 32 runs" in html
    assert "75/1" in html
    assert "43/5" in html
    assert "Not started" not in html
