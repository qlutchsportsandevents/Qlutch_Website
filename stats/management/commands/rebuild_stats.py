"""Rebuild every cached table from the ball log: `manage.py rebuild_stats [--match ID]`."""

from django.core.management.base import BaseCommand
from django.db import transaction

from matches.models import Match
from matches.services import recompute_match
from stats.services import rebuild_standings
from tournaments.models import Group


class Command(BaseCommand):
    help = "Recompute matches, innings, player stats and points tables from the ball log."

    def add_arguments(self, parser):
        parser.add_argument("--match", type=int, help="Only this match (and its group).")

    def handle(self, *args, **options):
        matches = Match.objects.exclude(rules_snapshot=None).order_by("id")
        if options["match"]:
            matches = matches.filter(pk=options["match"])
        groups = set()
        with transaction.atomic():
            for match in matches:
                recompute_match(match)
                if match.group_id:
                    groups.add(match.group_id)
            if not options["match"]:
                groups = set(Group.objects.values_list("pk", flat=True))
            for group in Group.objects.filter(pk__in=groups):
                rebuild_standings(group)
        self.stdout.write(
            self.style.SUCCESS(f"Rebuilt {matches.count()} matches and {len(groups)} tables.")
        )
