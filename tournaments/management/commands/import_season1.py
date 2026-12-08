"""Season 1 results, imported from CricHeroes: `manage.py import_season1`.

The Qlutch Champions Trophy Season 1 (5 Dec 2026, OMR Sports Arena) was scored on
CricHeroes, so there is no ball log here. This creates the tournament, its 8 teams, two
groups, the semi-finals and final, and all 15 matches as completed with their final
scores (`Match.imported_scores`). The group tables are built from those scores.

Safe to run again: it updates the same rows instead of adding new ones.
"""

from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from matches.models import Match
from stats.services import rebuild_standings
from teams.models import Team
from tournaments.models import Group, GroupTeam, Registration, Stage, Tournament, TournamentRules

SOURCE = "https://cricheroes.com/tournament/2292300/qlutch-champions-trophy-season-1"
NAME = "Qlutch Champions Trophy Season 1"
VENUE = "OMR Sports Arena, Chennai"
PLAYED_ON = date(2026, 12, 5)
OVERS = 6

GROUPS = {
    "A": ["RETIRED VI", "CricIT Super Kings", "Og titans", "TopGun Falcons"],
    "B": ["Chengalpattu Street CRICKETERS", "Tornadoz", "Black Knights", "KVI Maindans"],
}

# In the order they were played. Team A batted first in every match.
# (number, stage, group or code, team A, "runs/wkts", overs, team B, "runs/wkts", overs,
#  winner, result, CricHeroes scorecard id)
MATCHES = [
    (
        1,
        "group",
        "A",
        "TopGun Falcons",
        "47/4",
        "6.0",
        "CricIT Super Kings",
        "51/3",
        "4.5",
        "b",
        "CricIT Super Kings won by 3 wickets",
        28706953,
    ),
    (
        2,
        "group",
        "A",
        "Og titans",
        "44/2",
        "6.0",
        "RETIRED VI",
        "45/0",
        "3.3",
        "b",
        "RETIRED VI won by 7 wickets",
        28707931,
    ),
    (
        3,
        "group",
        "A",
        "RETIRED VI",
        "78/0",
        "6.0",
        "TopGun Falcons",
        "30/4",
        "6.0",
        "a",
        "RETIRED VI won by 48 runs",
        28708728,
    ),
    (
        4,
        "group",
        "A",
        "Og titans",
        "71/1",
        "6.0",
        "CricIT Super Kings",
        "65/4",
        "6.0",
        "a",
        "Og titans won by 6 runs",
        28709711,
    ),
    (
        5,
        "group",
        "A",
        "RETIRED VI",
        "59/3",
        "6.0",
        "CricIT Super Kings",
        "61/2",
        "4.3",
        "b",
        "CricIT Super Kings won by 4 wickets",
        28710858,
    ),
    (
        6,
        "group",
        "A",
        "Og titans",
        "85/2",
        "6.0",
        "TopGun Falcons",
        "69/1",
        "6.0",
        "a",
        "Og titans won by 16 runs",
        28711692,
    ),
    (
        7,
        "group",
        "B",
        "Black Knights",
        "107/1",
        "6.0",
        "KVI Maindans",
        "35/5",
        "5.2",
        "a",
        "Black Knights won by 72 runs",
        28713206,
    ),
    (
        8,
        "group",
        "B",
        "Chengalpattu Street CRICKETERS",
        "71/1",
        "6.0",
        "Tornadoz",
        "63/3",
        "6.0",
        "a",
        "Chengalpattu Street CRICKETERS won by 8 runs",
        28713967,
    ),
    (
        9,
        "group",
        "B",
        "Black Knights",
        "54/2",
        "6.0",
        "Chengalpattu Street CRICKETERS",
        "50/4",
        "6.0",
        "a",
        "Black Knights won by 4 runs",
        28714847,
    ),
    (
        10,
        "group",
        "B",
        "Tornadoz",
        "116/4",
        "6.0",
        "KVI Maindans",
        "54/1",
        "6.0",
        "a",
        "Tornadoz won by 62 runs",
        28715787,
    ),
    (
        11,
        "group",
        "B",
        "Black Knights",
        "44/3",
        "6.0",
        "Tornadoz",
        "45/1",
        "3.4",
        "b",
        "Tornadoz won by 8 wickets",
        28716633,
    ),
    (
        12,
        "group",
        "B",
        "Chengalpattu Street CRICKETERS",
        "144/2",
        "6.0",
        "KVI Maindans",
        "32/4",
        "6.0",
        "a",
        "Chengalpattu Street CRICKETERS won by 112 runs",
        28717474,
    ),
    (
        13,
        "semi",
        "SF1",
        "Tornadoz",
        "62/3",
        "6.0",
        "RETIRED VI",
        "57/1",
        "6.0",
        "a",
        "Tornadoz won by 5 runs",
        28719071,
    ),
    (
        14,
        "semi",
        "SF2",
        "Chengalpattu Street CRICKETERS",
        "78/4",
        "6.0",
        "CricIT Super Kings",
        "26/5",
        "4.1",
        "a",
        "Chengalpattu Street CRICKETERS won by 52 runs",
        28719901,
    ),
    (
        15,
        "final",
        "F",
        "Chengalpattu Street CRICKETERS",
        "75/1",
        "6.0",
        "Tornadoz",
        "43/5",
        "5.1",
        "a",
        "Chengalpattu Street CRICKETERS won by 32 runs",
        28720825,
    ),
]

# Who each knockout slot was, as the fixtures would have named them.
SOURCES = {
    "SF1": ("B2", "A1"),
    "SF2": ("B1", "A2"),
    "F": ("Winner SF2", "Winner SF1"),
}


def innings(score: str, overs: str, *, ended_early_means_all_out: bool) -> dict:
    runs, wickets = (int(x) for x in score.split("/"))
    whole, part = (int(x) for x in overs.split("."))
    balls = whole * 6 + part
    # A side that stops short of its overs either reached the target or was bowled out.
    all_out = ended_early_means_all_out and balls < OVERS * 6
    return {"runs": runs, "wickets": wickets, "balls": balls, "all_out": all_out}


class Command(BaseCommand):
    help = "Create or update the Qlutch Champions Trophy Season 1 from its CricHeroes results."

    @transaction.atomic
    def handle(self, *args, **options):
        tournament, created = Tournament.objects.update_or_create(
            name=NAME,
            defaults={
                "venue": VENUE,
                "starts_on": PLAYED_ON,
                "ends_on": PLAYED_ON,
                "status": Tournament.Status.COMPLETED,
                "format": Tournament.Format.GROUPS_KNOCKOUT,
                "max_teams": 8,
                "is_public": True,
            },
        )
        TournamentRules.objects.update_or_create(
            tournament=tournament, defaults={"overs_per_innings": OVERS, "players_per_side": 7}
        )

        group_stage, _ = Stage.objects.update_or_create(
            tournament=tournament,
            kind=Stage.Kind.GROUP,
            defaults={"order": 0, "name": "Group stage"},
        )
        stages = {
            "group": group_stage,
            "semi": Stage.objects.update_or_create(
                tournament=tournament,
                kind=Stage.Kind.SEMI_FINAL,
                defaults={"order": 1, "name": "Semi-finals"},
            )[0],
            "final": Stage.objects.update_or_create(
                tournament=tournament, kind=Stage.Kind.FINAL, defaults={"order": 2, "name": "Final"}
            )[0],
        }

        teams: dict[str, Team] = {}
        groups: dict[str, Group] = {}
        for group_name, names in GROUPS.items():
            group, _ = Group.objects.get_or_create(stage=group_stage, name=group_name)
            groups[group_name] = group
            for seed, name in enumerate(names, start=1):
                team = Team.objects.filter(name__iexact=name).first() or Team.objects.create(
                    name=name
                )
                teams[name] = team
                Registration.objects.update_or_create(
                    tournament=tournament,
                    team=team,
                    defaults={"status": Registration.Status.APPROVED},
                )
                GroupTeam.objects.update_or_create(group=group, team=team, defaults={"seed": seed})

        for (
            number,
            stage,
            where,
            a,
            a_score,
            a_overs,
            b,
            b_score,
            b_overs,
            won,
            result,
            ch_id,
        ) in MATCHES:
            winner = teams[a] if won == "a" else teams[b]
            code = "" if stage == "group" else where
            a_source, b_source = SOURCES.get(code, ("", ""))
            Match.objects.update_or_create(
                tournament=tournament,
                number=number,
                defaults={
                    "stage": stages[stage],
                    "group": groups[where] if stage == "group" else None,
                    "code": code,
                    "team_a": teams[a],
                    "team_b": teams[b],
                    "team_a_source": a_source,
                    "team_b_source": b_source,
                    "venue": VENUE,
                    "status": Match.Status.COMPLETED,
                    "result_type": Match.ResultType.WIN,
                    "winner": winner,
                    "decided_by": Match.DecidedBy.NORMAL,
                    "result_text": result,
                    "imported_scores": {
                        # Batting first, stopping early can only mean all out.
                        "a": innings(a_score, a_overs, ended_early_means_all_out=True),
                        # Chasing, stopping early means all out only for the losing side.
                        "b": innings(b_score, b_overs, ended_early_means_all_out=won == "a"),
                        "source": f"https://cricheroes.com/scorecard/{ch_id}/",
                    },
                },
            )

        for group in groups.values():
            rebuild_standings(group)

        verb = "Created" if created else "Updated"
        self.stdout.write(
            self.style.SUCCESS(
                f"{verb} {NAME}: {len(teams)} teams, {len(MATCHES)} matches. Source: {SOURCE}"
            )
        )
