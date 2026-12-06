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
from core.models import audit

from .models import Team, TeamInvite, TeamMembership

Role = TeamMembership.Role
ACTIVE = TeamMembership.Status.ACTIVE

INVITE_USED_UP = "invite_used_up"
ALREADY_MEMBER = "already_member"
NOT_A_MEMBER = "not_a_member"
CAPTAIN_MUST_HAND_OVER = "captain_must_hand_over"
BAD_NAME = "bad_name"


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


@transaction.atomic
def create_team(user: User, name: str, home_area: str = "") -> Team:
    """A new team, with the creator as its captain."""
    name = " ".join(name.split())
    if not name:
        raise TeamServiceError(BAD_NAME, "Give the team a name.")
    if Team.objects.filter(name__iexact=name).exists():
        raise TeamServiceError(BAD_NAME, f"There's already a team called {name}.")
    player = ensure_profile(user)
    team = Team.objects.create(name=name, home_area=home_area.strip(), created_by=user)
    TeamMembership.objects.create(team=team, player=player, role=Role.CAPTAIN)
    audit(user, "create_team", team)
    return team


@transaction.atomic
def update_team(team: Team, *, name: str, home_area: str, by: User) -> Team:
    name = " ".join(name.split())
    if not name:
        raise TeamServiceError(BAD_NAME, "Give the team a name.")
    if Team.objects.filter(name__iexact=name).exclude(pk=team.pk).exists():
        raise TeamServiceError(BAD_NAME, f"There's already a team called {name}.")
    before = {"name": team.name, "home_area": team.home_area}
    team.name, team.home_area = name, home_area.strip()
    team.save(update_fields=["name", "home_area", "updated_at"])
    audit(by, "edit_team", team, before=before, after={"name": name, "home_area": team.home_area})
    return team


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
def join_team(invite: TeamInvite, user: User) -> TeamMembership:
    invite = TeamInvite.objects.select_for_update().get(pk=invite.pk)
    if not invite.usable:
        raise TeamServiceError(
            INVITE_USED_UP, "This invite link has expired. Ask your captain for a new one."
        )
    player = ensure_profile(user)
    if invite.team.memberships.filter(player=player, status=ACTIVE).exists():
        raise TeamServiceError(ALREADY_MEMBER, f"You're already in {invite.team.name}.")
    membership = TeamMembership.objects.create(team=invite.team, player=player)
    TeamInvite.objects.filter(pk=invite.pk).update(uses=F("uses") + 1)
    audit(user, "join_team", invite.team, after={"player": player.pk})
    return membership


# --- Roles and leaving -----------------------------------------------------------------------


@transaction.atomic
def transfer_captaincy(team: Team, to: PlayerProfile, *, by: User) -> TeamMembership:
    """Hand the captaincy to another member. The old captain becomes vice-captain."""
    new = _membership(team, to)
    if new.role == Role.CAPTAIN:
        return new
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
        after={"player": player.pk},
    )
    return m
