"""Everything that changes a team: creating it, invites, joining, roles and leaving.

Views call these and only translate the errors. Every change is audited.
"""

from __future__ import annotations

from urllib.parse import quote

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from accounts.models import PlayerProfile, User
from accounts.services import ensure_profile
from core.models import Sport, audit
from core.names import MESSAGE, is_rude
from tournaments.models import Registration, Tournament

from .models import Team, TeamInvite, TeamMembership

Role = TeamMembership.Role
ACTIVE = TeamMembership.Status.ACTIVE

INVITE_USED_UP = "invite_used_up"
ALREADY_MEMBER = "already_member"
NOT_A_MEMBER = "not_a_member"
CAPTAIN_MUST_HAND_OVER = "captain_must_hand_over"
BAD_NAME = "bad_name"
BAD_PLAYERS = "bad_players"
CANNOT_CLAIM = "cannot_claim"
NEEDS_ACCOUNT = "needs_account"

MAX_PLAYERS = 30


class TeamServiceError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def active_members(team: Team):
    """Captain first, then vice-captains, then everyone else by name."""
    order = {Role.CAPTAIN: 0, Role.VICE: 1, Role.PLAYER: 2}
    rows = team.memberships.filter(status=ACTIVE).select_related("player", "player__user")
    return sorted(rows, key=lambda m: (order[m.role], m.player.display_name.lower()))


def _membership(team: Team, player: PlayerProfile) -> TeamMembership:
    m = team.memberships.filter(player=player, status=ACTIVE).first()
    if m is None:
        raise TeamServiceError(NOT_A_MEMBER, f"{player.display_name} isn't in {team.name}.")
    return m


def name_taken(name: str, organiser_id: int | None, sport: str = Sport.CRICKET) -> bool:
    """Is there a team of this name already? Qlutch's teams and each organiser's teams are
    separate lists, and so is each sport, so two events can both have a Chargers."""
    return Team.objects.filter(
        name__iexact=name, organiser_id=organiser_id, sport=sport, kind=Team.Kind.CLUB
    ).exists()


@transaction.atomic
def create_team(
    user: User, name: str, home_area: str = "", *, organiser=None, sport: str = Sport.CRICKET
) -> Team:
    """A new team, with the creator as its captain. `organiser` when it is made to enter
    their event."""
    name = " ".join(name.split())
    if not name:
        raise TeamServiceError(BAD_NAME, "Give the team a name.")
    if is_rude(name):
        raise TeamServiceError(BAD_NAME, MESSAGE)
    if name_taken(name, organiser.pk if organiser else None, sport):
        raise TeamServiceError(BAD_NAME, f"There's already a team called {name}.")
    player = ensure_profile(user)
    team = Team.objects.create(
        name=name,
        home_area=home_area.strip(),
        created_by=user,
        organiser=organiser,
        sport=sport,
    )
    TeamMembership.objects.create(team=team, player=player, role=Role.CAPTAIN)
    audit(user, "create_team", team)
    return team


@transaction.atomic
def update_team(team: Team, *, name: str, home_area: str, by: User) -> Team:
    name = " ".join(name.split())
    if not name:
        raise TeamServiceError(BAD_NAME, "Give the team a name.")
    if is_rude(name):
        raise TeamServiceError(BAD_NAME, MESSAGE)
    if name.casefold() != team.name.casefold() and name_taken(name, team.organiser_id, team.sport):
        raise TeamServiceError(BAD_NAME, f"There's already a team called {name}.")
    before = {"name": team.name, "home_area": team.home_area}
    team.name, team.home_area = name, home_area.strip()
    team.save(update_fields=["name", "home_area", "updated_at"])
    audit(by, "edit_team", team, before=before, after={"name": name, "home_area": team.home_area})
    return team


# --- Players without an account --------------------------------------------------------------


def _open_entries(team: Team):
    """The team's entries in tournaments that aren't over: their squads follow the team."""
    return team.registrations.filter(
        status__in=(Registration.Status.PENDING, Registration.Status.APPROVED),
    ).exclude(tournament__status=Tournament.Status.COMPLETED)


def unclaimed_players(team: Team) -> list[PlayerProfile]:
    """Names the captain typed in that nobody has signed in as yet. Never the captain:
    claiming that name would hand over the team."""
    return [
        m.player
        for m in active_members(team)
        if m.player.user_id is None and m.role != Role.CAPTAIN
    ]


@transaction.atomic
def add_players(team: Team, names: str, *, by: User) -> list[PlayerProfile]:
    """Add players by name, one per line or separated by commas. They need no account: they
    can be picked and scored, and can claim their name later from the invite link."""
    Team.objects.select_for_update().get(pk=team.pk)
    taken = {m.player.display_name.casefold() for m in active_members(team)}
    size = len(taken)
    fresh: list[str] = []
    for raw in names.replace(",", "\n").splitlines():
        name = " ".join(raw.split())
        if not name or name.casefold() in taken:
            continue
        if len(name) > 60:
            raise TeamServiceError(BAD_PLAYERS, f"That name is too long: {name[:30]}…")
        if is_rude(name):
            raise TeamServiceError(BAD_PLAYERS, f"{MESSAGE} ({name})")
        taken.add(name.casefold())
        fresh.append(name)
    if not fresh:
        raise TeamServiceError(BAD_PLAYERS, "Type at least one name that isn't in the team yet.")
    if size + len(fresh) > MAX_PLAYERS:
        raise TeamServiceError(BAD_PLAYERS, f"A team can have up to {MAX_PLAYERS} players.")
    players = [PlayerProfile.objects.create(display_name=name) for name in fresh]
    TeamMembership.objects.bulk_create(TeamMembership(team=team, player=p) for p in players)
    for entry in _open_entries(team):
        entry.squad.add(*players)
    audit(by, "add_players", team, after={"players": [p.pk for p in players]})
    return players


def _has_played(player: PlayerProfile) -> bool:
    return player.match_squads.exists() or player.awards.exists()


def _claim(team: Team, user: User, player_id: int) -> TeamMembership:
    """Make a typed-in name this user's own player, keeping the matches already scored."""
    guest = (
        PlayerProfile.objects.select_for_update()
        .filter(pk=player_id, pk__in=[p.pk for p in unclaimed_players(team)])
        .first()
    )
    if guest is None:
        raise TeamServiceError(CANNOT_CLAIM, "Someone has already taken that name. Pick again.")
    mine = ensure_profile(user)
    if not _has_played(guest):
        # Nothing scored under the typed-in name: the user's own profile takes its place.
        membership = _membership(team, guest)
        membership.player = mine
        membership.save(update_fields=["player", "updated_at"])
        for entry in team.registrations.filter(squad=guest):
            entry.squad.add(mine)
            entry.squad.remove(guest)
        if not guest.memberships.exists():
            guest.delete()
        return membership
    if _has_played(mine):
        raise TeamServiceError(
            CANNOT_CLAIM,
            f"You and {guest.display_name} both have a record already. Ask Qlutch to join them up.",
        )
    for field in ("phone", "photo", "playing_role", "batting_hand", "bowling_style", "area"):
        if not getattr(guest, field):
            setattr(guest, field, getattr(mine, field))
    guest.looking_for_team = mine.looking_for_team
    for entry in mine.registrations.all():
        entry.squad.add(guest)
    mine.memberships.update(player=guest)
    mine.delete()
    guest.user = user
    guest.save()
    return _membership(team, guest)


# --- Invites ---------------------------------------------------------------------------------


def current_invite(team: Team) -> TeamInvite | None:
    """The newest invite that still works, if any."""
    for invite in team.invites.order_by("-created_at", "-id")[:5]:
        if invite.usable:
            return invite
    return None


@transaction.atomic
def new_invite(team: Team, *, by: User) -> TeamInvite:
    """A fresh link; older links stop working, so a leaked link can be killed."""
    team.invites.filter(expires_at__gt=timezone.now()).update(expires_at=timezone.now())
    invite = TeamInvite.objects.create(team=team, created_by=by)
    audit(by, "new_invite", team)
    return invite


def whatsapp_url(invite: TeamInvite, join_url: str) -> str:
    """A wa.me link that opens WhatsApp with the invite message ready to send."""
    text = f"Join {invite.team.name} on Qlutch: {join_url}"
    return f"https://wa.me/?text={quote(text, safe='')}"


@transaction.atomic
def join_team(invite: TeamInvite, user: User, *, claim: int | None = None) -> TeamMembership:
    """Join by link, either as a new player or by claiming a name the captain typed in."""
    invite = TeamInvite.objects.select_for_update().get(pk=invite.pk)
    if not invite.usable:
        raise TeamServiceError(
            INVITE_USED_UP, "This invite link has expired. Ask your captain for a new one."
        )
    player = ensure_profile(user)
    if invite.team.memberships.filter(player=player, status=ACTIVE).exists():
        raise TeamServiceError(ALREADY_MEMBER, f"You're already in {invite.team.name}.")
    if claim is None:
        membership = TeamMembership.objects.create(team=invite.team, player=player)
        for entry in _open_entries(invite.team):
            entry.squad.add(player)
    else:
        membership = _claim(invite.team, user, claim)
    TeamInvite.objects.filter(pk=invite.pk).update(uses=F("uses") + 1)
    audit(
        user,
        "join_team",
        invite.team,
        after={"player": membership.player_id, "claimed": claim},
    )
    return membership


# --- Roles and leaving -----------------------------------------------------------------------


@transaction.atomic
def transfer_captaincy(team: Team, to: PlayerProfile, *, by: User) -> TeamMembership:
    """Hand the captaincy to another member. The old captain becomes vice-captain."""
    new = _membership(team, to)
    if new.role == Role.CAPTAIN:
        return new
    if to.user_id is None:
        raise TeamServiceError(
            NEEDS_ACCOUNT, f"{to.display_name} needs to join with the invite link first."
        )
    old = team.memberships.select_for_update().filter(status=ACTIVE, role=Role.CAPTAIN).first()
    if old is not None:  # demote first: one active captain per team
        old.role = Role.VICE
        old.save(update_fields=["role", "updated_at"])
    new.role = Role.CAPTAIN
    new.save(update_fields=["role", "updated_at"])
    audit(
        by,
        "transfer_captaincy",
        team,
        before={"captain": old.player_id if old else None},
        after={"captain": to.pk},
    )
    return new


@transaction.atomic
def set_role(team: Team, player: PlayerProfile, role: str, *, by: User) -> TeamMembership:
    """Make a member vice-captain or an ordinary player (captaincy is transferred)."""
    if role not in (Role.VICE, Role.PLAYER):
        raise ValueError(role)
    m = _membership(team, player)
    if m.role == Role.CAPTAIN:
        raise TeamServiceError(CAPTAIN_MUST_HAND_OVER, "Make someone else captain first.")
    before = m.role
    m.role = role
    m.save(update_fields=["role", "updated_at"])
    audit(
        by,
        "set_team_role",
        team,
        before={"role": before},
        after={"player": player.pk, "role": role},
    )
    return m


@transaction.atomic
def remove_member(team: Team, player: PlayerProfile, *, by: User) -> TeamMembership:
    """The captain removes someone, or a player leaves. A captain must hand over first."""
    m = _membership(team, player)
    if m.role == Role.CAPTAIN:
        raise TeamServiceError(
            CAPTAIN_MUST_HAND_OVER, "Make someone else captain before the captain leaves."
        )
    m.status = TeamMembership.Status.LEFT
    m.save(update_fields=["status", "updated_at"])
    audit(
        by,
        "leave_team" if player.user_id == by.pk else "remove_member",
        team,
        after={"player": player.pk, "name": player.display_name},
    )
    for entry in _open_entries(team):
        entry.squad.remove(player)
    if (
        player.user_id is None
        and not _has_played(player)
        and not player.memberships.filter(status=ACTIVE).exists()
    ):
        player.delete()  # a typed-in name that was never used, e.g. a spelling mistake
    return m
