"""Local demo data: `manage.py seed_demo`. Refuses to run with DEBUG off.

Creates a 6-over, 7-a-side tournament with two registered teams, one match and a
scorer account (demo-scorer@qlutch.test, password DEMO_PASSWORD below) assigned to it;
two more teams nobody has entered yet; and a staff account (demo-staff@qlutch.test,
same password) for trying the tournament pages at /staff/.
Safe to run again: it reuses what already exists and adds a fresh match.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import PlayerProfile, User
from matches.models import Match, ScorerAssignment
from teams.models import Team, TeamMembership
from tournaments.models import Group, GroupTeam, Registration, Stage, Tournament, TournamentRules

DEMO_PASSWORD = "qlutch-demo-local"  # local development only
SQUADS = {
    "Velachery Vipers": ["Arjun", "Karthik", "Pranav", "Dinesh", "Sanjay", "Vikram", "Naveen"],
    "Adyar Avengers": ["Rahul", "Surya", "Hari", "Bala", "Gokul", "Manoj", "Siddharth"],
}
SPARE_TEAMS = {
    "Mylapore Mavericks": ["Ashwin", "Bharath", "Chetan", "Deepak", "Ezhil", "Farhan", "Ganesh"],
    "Tambaram Titans": ["Imran", "Jagan", "Kishore", "Lokesh", "Mani", "Nithin", "Om"],
}


class Command(BaseCommand):
    help = "Create local demo data for trying the scorer screen."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DEBUG on (local development).")
        tournament, _ = Tournament.objects.get_or_create(
            name="Demo Cup", defaults={"status": Tournament.Status.LIVE}
        )
        TournamentRules.objects.get_or_create(tournament=tournament)
        stage, _ = Stage.objects.get_or_create(
            tournament=tournament, kind=Stage.Kind.LEAGUE, defaults={"name": "League"}
        )
        group, _ = Group.objects.get_or_create(stage=stage, name="A")
        teams = []
        for seed, (team_name, names) in enumerate(SQUADS.items(), start=1):
            team, _ = Team.objects.get_or_create(name=team_name)
            reg, _ = Registration.objects.get_or_create(
                tournament=tournament, team=team, defaults={"status": Registration.Status.APPROVED}
            )
            GroupTeam.objects.get_or_create(group=group, team=team, defaults={"seed": seed})
            for i, first in enumerate(names):
                reg.squad.add(self._member(team, first, captain=i == 0))
            teams.append(team)

        for team_name, names in SPARE_TEAMS.items():
            team, _ = Team.objects.get_or_create(name=team_name)
            for i, first in enumerate(names):
                self._member(team, first, captain=i == 0)

        scorer = self._account("demo-scorer@qlutch.test")
        self._account("demo-staff@qlutch.test", is_staff=True)
        number = Match.objects.filter(tournament=tournament).count() + 1
        match = Match.objects.create(
            tournament=tournament,
            stage=stage,
            group=group,
            number=number,
            team_a=teams[0],
            team_b=teams[1],
            venue="Demo turf",
        )
        ScorerAssignment.objects.create(match=match, user=scorer)
        self.stdout.write(
            self.style.SUCCESS(
                f"Match {number} ready. Sign in as demo-scorer@qlutch.test "
                f"(password in core/management/commands/seed_demo.py), then open /score/{match.pk}/"
                ". Staff pages: demo-staff@qlutch.test at /staff/"
            )
        )

    @staticmethod
    def _account(email: str, **flags) -> User:
        user, created = User.objects.get_or_create(email=email, defaults=flags)
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save()
        return user

    @staticmethod
    def _member(team: Team, first: str, *, captain: bool) -> PlayerProfile:
        email = f"{first.lower()}@qlutch.test"
        user, _ = User.objects.get_or_create(email=email, defaults={"first_name": first})
        profile, _ = PlayerProfile.objects.get_or_create(
            user=user, defaults={"display_name": first}
        )
        TeamMembership.objects.get_or_create(
            team=team,
            player=profile,
            status=TeamMembership.Status.ACTIVE,
            defaults={"role": "captain" if captain else "player"},
        )
        return profile
