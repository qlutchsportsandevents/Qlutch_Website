"""Everything that changes a tournament: registrations, fixtures, fixture edits, scorers,
and filling knockout placeholders. Views call these and only translate the errors.

Fixtures come from the pure generators in `scoring/fixtures.py`; this module saves them as
Stage, Group and Match rows. A knockout slot that isn't known yet is stored as its label in
`Match.team_a_source` / `team_b_source` ("A1", "League #2", "Winner SF1", "Loser SF2").
`fill_placeholders` turns labels into teams once the groups or feeder matches finish, and
back into blanks if a result is undone before the knockout match starts.
"""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from accounts.models import PlayerProfile, User
from core.models import audit
from matches.models import Match, MatchSquad, ScorerAssignment
from scoring.fixtures import (
    MAX_KNOCKOUT,
    KnockoutFixture,
    Slot,
    SlotKind,
    knockout,
    knockout_from_groups,
    knockout_from_league,
    order_matches,
    round_robin,
    snake_groups,
)
from stats.models import TeamStanding
from teams.models import Team, TeamMembership

from . import alerts
from .models import Group, GroupTeam, Registration, Stage, Tournament, TournamentScorer

FINAL = (Match.Status.COMPLETED, Match.Status.ABANDONED)

# Stable error codes for the UI and API.
ALREADY_REGISTERED = "already_registered"
TOURNAMENT_FULL = "tournament_full"
NOT_ENOUGH_TEAMS = "not_enough_teams"
BAD_FORMAT_OPTIONS = "bad_format_options"
FIXTURES_STARTED = "fixtures_started"
MATCH_STARTED = "match_started"
BAD_TEAMS = "bad_teams"
UNKNOWN_USER = "unknown_user"
BAD_SQUAD = "bad_squad"
REGISTRATION_CLOSED = "registration_closed"
ONE_TEAM_EACH = "one_team_each"
SPIN_CLOSED = "spin_closed"
GROUPS_UNEVEN = "groups_uneven"


class TournamentServiceError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


# --- Tournament -------------------------------------------------------------------------------


@transaction.atomic
def save_tournament(tournament: Tournament, rules, *, by) -> Tournament:
    """Save a tournament and its rules (both validated). New or edited.

    Matches that have had their toss keep the rules frozen at the toss.
    """
    created = tournament.pk is None
    tournament.save()
    rules.tournament = tournament
    rules.save()
    if not created:  # the points system may have changed
        from stats.services import rebuild_standings  # stats imports tournaments

        for group in Group.objects.filter(stage__tournament=tournament):
            rebuild_standings(group)
    audit(by, "create_tournament" if created else "edit_tournament", tournament)
    return tournament


@transaction.atomic
def set_status(tournament: Tournament, status: str, *, by) -> Tournament:
    if status not in Tournament.Status.values:
        raise ValueError(status)
    before = tournament.status
    tournament.status = status
    tournament.save(update_fields=["status", "updated_at"])
    audit(by, "tournament_status", tournament, before={"status": before}, after={"status": status})
    return tournament


@transaction.atomic
def publish(tournament: Tournament, *, by) -> Tournament:
    """Show the tournament and open entries. From here the status moves by itself."""
    before = {"status": tournament.status, "is_public": tournament.is_public}
    if tournament.status == Tournament.Status.DRAFT:
        tournament.status = Tournament.Status.REGISTRATION
    tournament.is_public = True
    tournament.save(update_fields=["status", "is_public", "updated_at"])
    audit(by, "publish_tournament", tournament, before=before, after={"status": tournament.status})
    return tournament


@transaction.atomic
def unpublish(tournament: Tournament, *, by) -> Tournament:
    """Back to a draft, hidden from fans. Only before any match has started."""
    if tournament.matches.exclude(status=Match.Status.SCHEDULED).exists():
        raise TournamentServiceError(
            MATCH_STARTED, "A match has started, so this tournament stays published."
        )
    return set_status(tournament, Tournament.Status.DRAFT, by=by)


def mark_live(tournament: Tournament, *, by) -> None:
    """The first toss of a tournament takes it live, if staff haven't already."""
    if tournament.status in (Tournament.Status.DRAFT, Tournament.Status.REGISTRATION):
        set_status(tournament, Tournament.Status.LIVE, by=by)


# --- Registrations ---------------------------------------------------------------------------


def active_players(team: Team) -> list[PlayerProfile]:
    ids = team.memberships.filter(status=TeamMembership.Status.ACTIVE).values_list(
        "player_id", flat=True
    )
    return list(PlayerProfile.objects.filter(pk__in=ids).order_by("display_name"))


@transaction.atomic
def add_registration(tournament: Tournament, team: Team, *, by) -> Registration:
    """Enter a team (pending). Its squad starts as everyone currently in the team."""
    if team.sport != tournament.sport:
        raise TournamentServiceError(
            BAD_TEAMS, f"{team.name} plays {team.get_sport_display().lower()}."
        )
    if tournament.registrations.filter(team=team).exists():
        raise TournamentServiceError(ALREADY_REGISTERED, f"{team.name} is already entered.")
    reg = Registration.objects.create(tournament=tournament, team=team)
    reg.squad.set(active_players(team))
    audit(by, "register", reg)
    return reg


@transaction.atomic
def captain_register(tournament: Tournament, team: Team, *, by) -> Registration:
    """A captain enters their team and has a place at once, with everyone in the team as its
    squad. Entering again gives the same entry back, so a double tap does no harm.

    Nobody checks entries first, so a captain gets one team per tournament and a full
    tournament takes no more. Staff can still withdraw a team, or enter one themselves.
    """
    t = Tournament.objects.select_for_update().get(pk=tournament.pk)
    reg = t.registrations.filter(team=team).first()
    if reg is not None and reg.status == Registration.Status.APPROVED:
        return reg
    if reg is not None and reg.status != Registration.Status.PENDING:
        raise TournamentServiceError(
            ALREADY_REGISTERED, f"{team.name} isn't in {t.name} any more. Ask {t.run_by}."
        )
    if not t.takes_entries:
        raise TournamentServiceError(
            REGISTRATION_CLOSED, f"{t.name} isn't taking entries right now."
        )
    if entries_of(t, by).exclude(team=team).exists():
        raise TournamentServiceError(
            ONE_TEAM_EACH,
            f"You already have a team in {t.name}. Ask {t.run_by} to enter another.",
        )
    if places_left(t) == 0:
        raise TournamentServiceError(
            TOURNAMENT_FULL, f"All {t.max_teams} places in {t.name} are taken."
        )
    if reg is None:
        reg = add_registration(t, team, by=by)
    reg = set_registration_status(reg, Registration.Status.APPROVED, by=by)
    alerts.team_entered(reg)
    return reg


def places_left(tournament: Tournament) -> int | None:
    """None when there's no limit."""
    if not tournament.max_teams:
        return None
    taken = tournament.registrations.filter(status=Registration.Status.APPROVED).count()
    return max(tournament.max_teams - taken, 0)


def entries_of(tournament: Tournament, user):
    """Entries of the teams this user captains, whatever became of them."""
    return tournament.registrations.filter(
        team__in=Team.objects.filter(
            memberships__player__user=user,
            memberships__role=TeamMembership.Role.CAPTAIN,
            memberships__status=TeamMembership.Status.ACTIVE,
        )
    )


@transaction.atomic
def set_registration_status(reg: Registration, status: str, *, by) -> Registration:
    if status not in Registration.Status.values:
        raise ValueError(status)
    # Tournament first, then the entry: the same order as the group spin and the fixtures.
    t = Tournament.objects.select_for_update().get(pk=reg.tournament_id)
    reg = Registration.objects.select_for_update().get(pk=reg.pk)
    if status == Registration.Status.APPROVED and reg.status != status and t.max_teams:
        approved = t.registrations.filter(status=Registration.Status.APPROVED).count()
        if approved >= t.max_teams:
            raise TournamentServiceError(
                TOURNAMENT_FULL, f"{t.name} already has {t.max_teams} approved teams."
            )
    before = reg.status
    reg.status = status
    if status != Registration.Status.APPROVED:
        reg.drawn_group = ""  # gives the place in the group back
    reg.save()
    audit(by, "registration_status", reg, before={"status": before}, after={"status": status})
    if status == Registration.Status.APPROVED and before != status:
        alerts.team_confirmed(reg, by=by)
    return reg


@transaction.atomic
def set_payment(reg: Registration, status: str, *, by) -> Registration:
    reg = Registration.objects.select_for_update().get(pk=reg.pk)
    if status not in Registration.Payment.values:
        raise ValueError(status)
    before = reg.payment_status
    reg.payment_status = status
    marked = status != Registration.Payment.UNPAID
    reg.paid_marked_by = by if marked else None
    reg.paid_at = timezone.now() if marked else None
    reg.save()
    audit(by, "payment", reg, before={"payment": before}, after={"payment": status})
    return reg


@transaction.atomic
def set_squad(reg: Registration, player_ids: list[int], *, by) -> Registration:
    """The tournament squad: any of the team's current players."""
    allowed = {p.pk for p in active_players(reg.team)}
    if not player_ids or not set(player_ids) <= allowed:
        raise TournamentServiceError(BAD_SQUAD, "Pick players who are in the team.")
    before = sorted(reg.squad.values_list("pk", flat=True))
    reg.squad.set(player_ids)
    audit(by, "squad", reg, before={"squad": before}, after={"squad": sorted(player_ids)})
    return reg


# --- The group spin ---------------------------------------------------------------------------


@dataclass
class DrawGroup:
    name: str
    places: int
    entries: list[Registration] = field(default_factory=list)

    @property
    def left(self) -> int:
        return max(self.places - len(self.entries), 0)


@dataclass
class Draw:
    """Who has spun into which group, and who is still to spin."""

    groups: list[DrawGroup]
    waiting: list[Registration]
    #: Captains can spin right now.
    open: bool

    @property
    def started(self) -> bool:
        return any(g.entries for g in self.groups)

    def group(self, name: str) -> DrawGroup:
        return next(g for g in self.groups if g.name == name)


def spin_open(tournament: Tournament) -> bool:
    """Captains spin once the tournament is published, until its fixtures are made."""
    return (
        tournament.uses_spin
        and tournament.status not in (Tournament.Status.DRAFT, Tournament.Status.COMPLETED)
        and not tournament.matches.exists()
    )


def to_spin(teams) -> list[Registration]:
    """Entries of these teams whose captain can spin now: the filter form of `spin_open`."""
    return list(
        Registration.objects.filter(
            team__in=teams,
            status=Registration.Status.APPROVED,
            drawn_group="",
            tournament__is_public=True,
            tournament__captains_spin=True,
            tournament__format=Tournament.Format.GROUPS_KNOCKOUT,
            tournament__matches=None,
        )
        .exclude(tournament__status__in=(Tournament.Status.DRAFT, Tournament.Status.COMPLETED))
        .select_related("tournament", "team")
        .order_by("tournament__starts_on", "id")
    )


def group_draw(tournament: Tournament) -> Draw:
    """Each group has half the places: half of `max_teams`, or of the approved teams when
    there is no limit (or more teams were let in than the limit)."""
    approved = list(
        tournament.registrations.filter(status=Registration.Status.APPROVED)
        .select_related("team")
        .order_by("created_at", "id")
    )
    size = max(tournament.max_teams or 0, len(approved))
    groups = [
        DrawGroup(name, (size + 1) // 2, [r for r in approved if r.drawn_group == name])
        for name in Registration.DrawnGroup.values
    ]
    return Draw(groups, [r for r in approved if not r.drawn_group], spin_open(tournament))


def _pick_group(draw: Draw) -> str:
    """Every open place has the same chance, so a fuller group is less likely."""
    places = [g.name for g in draw.groups for _ in range(g.left)]
    return secrets.choice(places)


def _save_group(reg: Registration, name: str, *, by, action: str) -> Registration:
    before = reg.drawn_group
    reg.drawn_group = name
    reg.save(update_fields=["drawn_group", "updated_at"])
    audit(by, action, reg, before={"group": before}, after={"group": name})
    return reg


@transaction.atomic
def spin_group(reg: Registration, *, by) -> Registration:
    """Spin one approved team into Group A or B. A team spins once: asking again gives the
    same group back, so a double tap or a reload can't change it.

    The caller checks that `by` is the team's captain or staff.
    """
    t = Tournament.objects.select_for_update().get(pk=reg.tournament_id)
    reg = Registration.objects.select_related("team").get(pk=reg.pk)
    if reg.status != Registration.Status.APPROVED:
        raise TournamentServiceError(SPIN_CLOSED, "Qlutch has to confirm your team first.")
    if reg.drawn_group:
        return reg
    if not spin_open(t):
        raise TournamentServiceError(SPIN_CLOSED, f"{t.name} isn't spinning for groups right now.")
    reg = _save_group(reg, _pick_group(group_draw(t)), by=by, action="spin_group")
    alerts.group_known([reg])
    return reg


@transaction.atomic
def move_group(reg: Registration, name: str, *, by) -> Registration:
    """Staff put a team in the other group, full or not. Before any match starts."""
    if name not in Registration.DrawnGroup.values:
        raise ValueError(name)
    t = Tournament.objects.select_for_update().get(pk=reg.tournament_id)
    if not t.uses_spin or t.matches.exclude(status=Match.Status.SCHEDULED).exists():
        raise TournamentServiceError(SPIN_CLOSED, "The groups can't be changed any more.")
    reg = Registration.objects.select_related("team").get(pk=reg.pk)
    if reg.status != Registration.Status.APPROVED:
        raise TournamentServiceError(SPIN_CLOSED, f"Approve {reg.team.name} first.")
    reg = _save_group(reg, name, by=by, action="move_group")
    alerts.group_known([reg])
    return reg


def _spun_groups(tournament: Tournament, seeded: list[int], *, by) -> list[list[int]] | None:
    """The spun groups as team ids in seed order, or None if nobody has spun.

    Teams that never spun are drawn now, into whichever group is smaller.
    """
    draw = group_draw(tournament)
    if not tournament.uses_spin or not draw.started:
        return None
    waiting = list(draw.waiting)
    secrets.SystemRandom().shuffle(waiting)
    for reg in waiting:
        sizes = {g.name: len(g.entries) for g in draw.groups}
        smallest = [name for name, n in sizes.items() if n == min(sizes.values())]
        name = secrets.choice(smallest)
        draw.group(name).entries.append(_save_group(reg, name, by=by, action="spin_group"))
    a, b = draw.groups
    if abs(len(a.entries) - len(b.entries)) > 1:
        raise TournamentServiceError(
            GROUPS_UNEVEN,
            f"Group A has {len(a.entries)} and Group B has {len(b.entries)}."
            " Move a team on the Teams page first.",
        )
    alerts.group_known(waiting)
    return [sorted((r.team_id for r in g.entries), key=seeded.index) for g in draw.groups]


# --- Fixture generation ----------------------------------------------------------------------


@dataclass
class FixturePlan:
    """What the staff chose on the fixtures form."""

    groups: int = 2  # groups + knockout only
    #: Round robin: teams into the play-offs (0 = none, 2 = final, 4 = semis, 8 = quarters).
    #: Groups: qualifiers per group (1 or 2). Knockout: ignored.
    qualifiers: int = 0
    third_place: bool = False
    double_round_robin: bool = False
    first_match_at: datetime | None = None
    minutes_between: int = 0
    #: Approved team ids, best seed first. Defaults to the order teams were entered.
    seeding: list[int] = field(default_factory=list)


_KO_STAGES = ("round_of_32", "round_of_16", "quarter_final", "semi_final", "third_place", "final")
_KO_ORDER = {kind: i for i, kind in enumerate(_KO_STAGES, start=2)}  # after the league


def approved_teams(tournament: Tournament) -> list[int]:
    """The ids of the teams playing, in the order they entered."""
    return list(
        tournament.registrations.filter(status=Registration.Status.APPROVED)
        .order_by("created_at", "id")
        .values_list("team_id", flat=True)
    )


def _seeded_teams(tournament: Tournament, seeding: list[int]) -> list[int]:
    approved = approved_teams(tournament)
    if seeding:
        if sorted(seeding) != sorted(approved):
            raise TournamentServiceError(BAD_TEAMS, "The seeding must list every approved team.")
        return list(seeding)
    return approved


def knockout_byes(tournament: Tournament) -> int:
    """How many teams would skip the first round of a straight knockout."""
    if tournament.format != Tournament.Format.KNOCKOUT:
        return 0
    teams = len(approved_teams(tournament))
    return 2 ** (teams - 1).bit_length() - teams if teams > 1 else 0


def _group_names(n: int) -> list[str]:
    return [chr(ord("A") + i) for i in range(n)]


@transaction.atomic
def generate_fixtures(tournament: Tournament, plan: FixturePlan, *, by) -> list[Match]:
    """Replace the tournament's stages and matches with a freshly generated set.

    Refused once any match has had its toss: from then on, edit fixtures one at a time.
    """
    tournament = Tournament.objects.select_for_update().get(pk=tournament.pk)
    if tournament.matches.exclude(status=Match.Status.SCHEDULED).exists():
        raise TournamentServiceError(
            FIXTURES_STARTED, "Matches have started; edit fixtures one at a time instead."
        )
    teams = _seeded_teams(tournament, plan.seeding)
    if len(teams) < 2:
        raise TournamentServiceError(NOT_ENOUGH_TEAMS, "Approve at least two teams first.")

    tournament.matches.all().delete()
    tournament.stages.all().delete()

    pairs: list[tuple[int, int, Group]] = []  # league/group matches, in playing order
    knockouts: list[KnockoutFixture] = []
    seeds_now: dict[int, int] = {}  # league position -> team, for a straight knockout
    fmt = tournament.format

    if fmt == Tournament.Format.ROUND_ROBIN:
        if plan.qualifiers not in (0, 2, 4, 8) or plan.qualifiers > len(teams):
            raise TournamentServiceError(
                BAD_FORMAT_OPTIONS, "Play-offs need 2, 4 or 8 teams, and no more than entered."
            )
        stage = Stage.objects.create(
            tournament=tournament, kind=Stage.Kind.LEAGUE, order=1, name="League"
        )
        group = Group.objects.create(stage=stage, name="League")
        _add_group_teams(group, teams)
        rounds = round_robin(teams, double=plan.double_round_robin)
        pairs = [(a, b, group) for a, b in order_matches(rounds)]
        if plan.qualifiers:
            knockouts = knockout_from_league(plan.qualifiers, third_place=plan.third_place)

    elif fmt == Tournament.Format.GROUPS_KNOCKOUT:
        if plan.groups not in (2, 4) or plan.qualifiers not in (1, 2):
            raise TournamentServiceError(
                BAD_FORMAT_OPTIONS, "Use 2 or 4 groups, with 1 or 2 teams going through from each."
            )
        if len(teams) < plan.groups * max(plan.qualifiers, 2):
            raise TournamentServiceError(
                NOT_ENOUGH_TEAMS, f"{plan.groups} groups need at least {plan.groups * 2} teams."
            )
        split = _spun_groups(tournament, teams, by=by)
        if split and plan.groups != len(split):
            raise TournamentServiceError(
                BAD_FORMAT_OPTIONS,
                "Captains have spun for 2 groups. For 4, turn the spin off in Settings.",
            )
        split = split or snake_groups(teams, plan.groups)
        stage = Stage.objects.create(
            tournament=tournament, kind=Stage.Kind.GROUP, order=1, name="Group stage"
        )
        names = _group_names(plan.groups)
        by_team: dict[int, Group] = {}
        all_rounds = []
        for name, members in zip(names, split, strict=True):
            group = Group.objects.create(stage=stage, name=name)
            _add_group_teams(group, members)
            by_team |= dict.fromkeys(members, group)
            all_rounds += round_robin(members, double=plan.double_round_robin)
        pairs = [(a, b, by_team[a]) for a, b in order_matches(all_rounds)]
        knockouts = knockout_from_groups(names, plan.qualifiers, third_place=plan.third_place)

    else:  # straight knockout, seeded
        if len(teams) > MAX_KNOCKOUT:
            raise TournamentServiceError(
                BAD_FORMAT_OPTIONS, f"A straight knockout takes up to {MAX_KNOCKOUT} teams."
            )
        knockouts = knockout(len(teams), third_place=plan.third_place)
        seeds_now = {i: t for i, t in enumerate(teams, start=1)}

    stages: dict[str, Stage] = {}
    for ko in knockouts:
        if ko.stage not in stages:
            stages[ko.stage] = Stage.objects.create(
                tournament=tournament,
                kind=ko.stage,
                order=_KO_ORDER[ko.stage],
                name=Stage.Kind(ko.stage).label,
            )

    created: list[Match] = []

    def when(i: int) -> datetime | None:
        if plan.first_match_at is None:
            return None
        return plan.first_match_at + timedelta(minutes=plan.minutes_between * i)

    for a, b, group in pairs:
        created.append(
            Match(
                tournament=tournament,
                sport=tournament.sport,
                stage=group.stage,
                group=group,
                team_a_id=a,
                team_b_id=b,
            )
        )
    for ko in knockouts:
        m = Match(
            tournament=tournament,
            sport=tournament.sport,
            stage=stages[ko.stage],
            code=ko.code,
        )
        for side, slot in (("a", ko.home), ("b", ko.away)):
            if slot.kind is SlotKind.LEAGUE_POSITION and seeds_now:
                setattr(m, f"team_{side}_id", seeds_now[slot.position])
            else:
                setattr(m, f"team_{side}_source", slot.label)
        created.append(m)
    for i, m in enumerate(created):
        m.number = i + 1
        m.scheduled_at = when(i)
        m.venue = tournament.venue
    Match.objects.bulk_create(created)
    audit(
        by,
        "generate_fixtures",
        tournament,
        after={"format": fmt, "matches": len(created), "plan": _plan_json(plan)},
    )
    return created


def _add_group_teams(group: Group, teams: list[int]) -> None:
    GroupTeam.objects.bulk_create(
        GroupTeam(group=group, team_id=t, seed=i) for i, t in enumerate(teams, start=1)
    )


def _plan_json(plan: FixturePlan) -> dict:
    return {
        "groups": plan.groups,
        "qualifiers": plan.qualifiers,
        "third_place": plan.third_place,
        "double_round_robin": plan.double_round_robin,
        "first_match_at": plan.first_match_at.isoformat() if plan.first_match_at else None,
        "minutes_between": plan.minutes_between,
    }


# --- Knockout placeholders -------------------------------------------------------------------

_LABEL = re.compile(
    r"^(?:(?P<group>[A-Z])(?P<gpos>\d+)"
    r"|League #(?P<lpos>\d+)"
    r"|(?P<which>Winner|Loser) (?P<code>[A-Z0-9]+))$"
)


def parse_slot(label: str) -> Slot | None:
    """The inverse of `Slot.label`. None for a blank or unrecognised label."""
    m = _LABEL.match(label or "")
    if m is None:
        return None
    if m["group"]:
        return Slot(SlotKind.GROUP_POSITION, position=int(m["gpos"]), group=m["group"])
    if m["lpos"]:
        return Slot(SlotKind.LEAGUE_POSITION, position=int(m["lpos"]))
    kind = SlotKind.WINNER_OF if m["which"] == "Winner" else SlotKind.LOSER_OF
    return Slot(kind, match_code=m["code"])


def _group_finished(group: Group) -> bool:
    statuses = list(group.matches.values_list("status", flat=True))
    return bool(statuses) and all(s in FINAL for s in statuses)


def resolve_slot(tournament: Tournament, slot: Slot) -> int | None:
    """The team in this slot, or None while it is still undecided."""
    if slot.kind in (SlotKind.GROUP_POSITION, SlotKind.LEAGUE_POSITION):
        groups = Group.objects.filter(stage__tournament=tournament)
        if slot.kind is SlotKind.GROUP_POSITION:
            groups = groups.filter(stage__kind=Stage.Kind.GROUP, name=slot.group)
        else:
            groups = groups.filter(stage__kind=Stage.Kind.LEAGUE)
        group = groups.first()
        if group is None or not _group_finished(group):
            return None
        row = TeamStanding.objects.filter(group=group, position=slot.position).first()
        return row.team_id if row else None
    feeder = tournament.matches.filter(code=slot.match_code).first()
    if feeder is None or feeder.status != Match.Status.COMPLETED or feeder.winner_id is None:
        return None
    if slot.kind is SlotKind.WINNER_OF:
        return feeder.winner_id
    return feeder.team_b_id if feeder.winner_id == feeder.team_a_id else feeder.team_a_id


@transaction.atomic
def fill_placeholders(tournament: Tournament) -> list[Match]:
    """Fill (or empty) every not-yet-started knockout slot from the latest results."""
    changed = []
    pending = (
        tournament.matches.select_for_update(of=("self",))
        .filter(status=Match.Status.SCHEDULED)
        .exclude(team_a_source="", team_b_source="")
    )
    for match in pending:
        updates = {}
        for side in ("a", "b"):
            slot = parse_slot(getattr(match, f"team_{side}_source"))
            if slot is None:
                continue
            team = resolve_slot(tournament, slot)
            if team != getattr(match, f"team_{side}_id"):
                updates[f"team_{side}_id"] = team
        if not updates:
            continue
        old = {match.team_a_id, match.team_b_id}
        for k, v in updates.items():
            setattr(match, k, v)
        if match.team_a_id is not None and match.team_a_id == match.team_b_id:
            continue  # an impossible pairing mid-edit; leave the match as it was
        Match.objects.filter(pk=match.pk).update(**updates, version=F("version") + 1)
        gone = old - {match.team_a_id, match.team_b_id} - {None}
        MatchSquad.objects.filter(match=match, team_id__in=gone).delete()
        changed.append(match)
    return changed


# --- Editing one fixture ---------------------------------------------------------------------


def _editable(match: Match) -> Match:
    match = Match.objects.select_for_update(of=("self",)).get(pk=match.pk)
    if match.status != Match.Status.SCHEDULED or match.balls.exists():
        raise TournamentServiceError(MATCH_STARTED, "This match has started; it can't be moved.")
    return match


@transaction.atomic
def update_fixture(
    match: Match,
    *,
    team_a: int | None,
    team_b: int | None,
    scheduled_at: datetime | None,
    venue: str,
    by,
) -> Match:
    """Change a not-yet-started match. Choosing a team by hand replaces its placeholder."""
    match = _editable(match)
    if team_a is not None and team_a == team_b:
        raise TournamentServiceError(BAD_TEAMS, "A team can't play itself.")
    if match.tournament_id:
        approved = set(
            Registration.objects.filter(
                tournament_id=match.tournament_id, status=Registration.Status.APPROVED
            ).values_list("team_id", flat=True)
        )
        if {t for t in (team_a, team_b) if t is not None} - approved:
            raise TournamentServiceError(BAD_TEAMS, "Pick teams approved for this tournament.")
    before = {
        "team_a": match.team_a_id,
        "team_b": match.team_b_id,
        "team_a_source": match.team_a_source,
        "team_b_source": match.team_b_source,
        "scheduled_at": match.scheduled_at.isoformat() if match.scheduled_at else None,
        "venue": match.venue,
    }
    old = {match.team_a_id, match.team_b_id}
    for side, team in (("a", team_a), ("b", team_b)):
        if team != getattr(match, f"team_{side}_id"):
            setattr(match, f"team_{side}_id", team)
            if team is not None:
                setattr(match, f"team_{side}_source", "")
    match.scheduled_at = scheduled_at
    match.venue = venue
    match.version = F("version") + 1
    match.save()
    match.refresh_from_db()
    MatchSquad.objects.filter(
        match=match, team_id__in=old - {match.team_a_id, match.team_b_id}
    ).delete()
    audit(by, "edit_fixture", match, before=before)
    return match


@transaction.atomic
def swap_sides(match: Match, *, by) -> Match:
    """Swap the two teams (and their placeholders): who is listed first."""
    match = _editable(match)
    match.team_a_id, match.team_b_id = match.team_b_id, match.team_a_id
    match.team_a_source, match.team_b_source = match.team_b_source, match.team_a_source
    match.version = F("version") + 1
    match.save()
    match.refresh_from_db()
    audit(by, "swap_sides", match)
    return match


@transaction.atomic
def move_fixture(match: Match, direction: int, *, by) -> Match:
    """Swap match numbers (and times) with the neighbouring match: playing order."""
    match = _editable(match)
    siblings = Match.objects.filter(tournament_id=match.tournament_id).exclude(number=None)
    other = (
        siblings.filter(number__gt=match.number).order_by("number").first()
        if direction > 0
        else siblings.filter(number__lt=match.number).order_by("-number").first()
    )
    if other is None:
        return match
    other = _editable(other)
    match.number, other.number = other.number, match.number
    match.scheduled_at, other.scheduled_at = other.scheduled_at, match.scheduled_at
    for m in (match, other):
        m.version = F("version") + 1
        m.save()
        m.refresh_from_db()
    audit(by, "move_fixture", match, after={"number": match.number})
    return match


@transaction.atomic
def create_team_for(tournament: Tournament, name: str, captain_email: str, *, by) -> Registration:
    """A new team, entered and approved at once. Staff use it when a captain hasn't
    made their team on Qlutch. With a captain's email (an account), they lead it;
    without one, the team starts empty and staff send its invite link."""
    from teams.services import (  # teams imports tournaments
        TeamServiceError,
        create_team,
        name_taken,
    )

    captain = _account(captain_email) if captain_email.strip() else None
    try:
        if captain:
            team = create_team(
                captain, name, organiser=tournament.organiser, sport=tournament.sport
            )
        else:
            name = " ".join(name.split())
            if not name:
                raise TeamServiceError("bad_name", "Give the team a name.")
            if name_taken(name, tournament.organiser_id, tournament.sport):
                raise TeamServiceError("bad_name", f"There's already a team called {name}.")
            team = Team.objects.create(
                name=name, created_by=by, sport=tournament.sport, organiser=tournament.organiser
            )
            audit(by, "create_team", team)
    except TeamServiceError as exc:
        raise TournamentServiceError(BAD_TEAMS, exc.message) from exc
    reg = add_registration(tournament, team, by=by)
    return set_registration_status(reg, Registration.Status.APPROVED, by=by)


def _admin_group():
    from django.contrib.auth.models import Group as AuthGroup

    from core.permissions import ADMIN_GROUP

    return AuthGroup.objects.get_or_create(name=ADMIN_GROUP)[0]


def admins() -> list[User]:
    from core.permissions import ADMIN_GROUP

    return list(
        User.objects.filter(Q(is_staff=True) | Q(groups__name=ADMIN_GROUP), is_active=True)
        .distinct()
        .order_by("email")
    )


@transaction.atomic
def add_admin(email: str, *, by) -> User:
    """Make someone a Qlutch admin: every tournament, every match."""
    user = _account(email)
    user.groups.add(_admin_group())
    audit(by, "add_admin", user)
    return user


@transaction.atomic
def remove_admin(user: User, *, by) -> None:
    """Take away the admin group. Django staff status stays with the Django admin."""
    if user == by:
        raise TournamentServiceError(UNKNOWN_USER, "You can't remove yourself.")
    user.groups.remove(_admin_group())
    audit(by, "remove_admin", user)


# --- Scorers ---------------------------------------------------------------------------------


def _account(email: str) -> User:
    """The account a scorer is given by email. They need one (sign in once first)."""
    user = User.objects.filter(email__iexact=email.strip()).first()
    if user is None:
        raise TournamentServiceError(
            UNKNOWN_USER, "No account with that email. Ask them to sign in to Qlutch once."
        )
    return user


@transaction.atomic
def assign_scorer(match: Match, email: str, *, by) -> ScorerAssignment:
    """Let someone score this match. They need an account (sign in once first)."""
    user = _account(email)
    already = match.scorers.filter(user=user, active=True).exists()
    assignment, _ = ScorerAssignment.objects.update_or_create(
        match=match, user=user, defaults={"active": True, "assigned_by": by}
    )
    if not already:
        alerts.scorer_added(user, match.tournament, match, by=by)
    audit(by, "assign_scorer", match, after={"user": user.pk})
    return assignment


@transaction.atomic
def remove_scorer(assignment: ScorerAssignment, *, by) -> None:
    assignment.active = False
    assignment.save()
    audit(by, "remove_scorer", assignment.match, after={"user": assignment.user_id})


@transaction.atomic
def assign_tournament_scorer(tournament: Tournament, email: str, *, by) -> TournamentScorer:
    """Let someone score every match in this tournament, matches made later included."""
    user = _account(email)
    already = tournament.scorers.filter(user=user, active=True).exists()
    scorer, _ = TournamentScorer.objects.update_or_create(
        tournament=tournament, user=user, defaults={"active": True, "assigned_by": by}
    )
    if not already:
        alerts.scorer_added(user, tournament, by=by)
    audit(by, "assign_tournament_scorer", tournament, after={"user": user.pk})
    return scorer


@transaction.atomic
def remove_tournament_scorer(scorer: TournamentScorer, *, by) -> None:
    """Take away the whole-tournament role. Matches they were added to one by one stay."""
    scorer.active = False
    scorer.save()
    audit(by, "remove_tournament_scorer", scorer.tournament, after={"user": scorer.user_id})
