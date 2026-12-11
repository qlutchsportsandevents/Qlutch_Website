"""Who may do what. One module, used by the web views and (later) the API alike.

Roles (plan section 6.1):
* Admin: staff, or in the "Qlutch admin" group. Full control.
* Scorer: an active ScorerAssignment for the match, or an active TournamentScorer for
  the match's tournament (scores every match in it).
* Captain: an active captain membership of the team.
* Player: owns their profile. Viewer: anyone, read-only.
"""

from __future__ import annotations

from django.db.models import Q

ADMIN_GROUP = "Qlutch admin"


def is_admin(user) -> bool:
    if not user.is_authenticated:
        return False
    return user.is_staff or user.groups.filter(name=ADMIN_GROUP).exists()


def can_score(user, match) -> bool:
    """Record the toss, pick XIs (as the scorer), score, and undo in this match."""
    if not user.is_authenticated:
        return False
    if is_admin(user):
        return True
    if match.scorers.filter(user=user, active=True).exists():
        return True
    return bool(
        match.tournament_id and match.tournament.scorers.filter(user=user, active=True).exists()
    )


def scorer_matches(user) -> Q:
    """Filter for the matches this user was given to score, one by one or by tournament.

    Spans two relations, so use it with `.distinct()`.
    """
    return Q(scorers__user=user, scorers__active=True) | Q(
        tournament__scorers__user=user, tournament__scorers__active=True
    )


def is_captain(user, team) -> bool:
    if not user.is_authenticated or team is None:
        return False
    return team.memberships.filter(player__user=user, role="captain", status="active").exists()


def can_manage_team(user, team) -> bool:
    """Invites, members and captaincy: the captain, or an admin."""
    return is_admin(user) or is_captain(user, team)


def can_see_phone(user, profile) -> bool:
    """A phone number is private: the player, an admin, and the captain of any team the
    player is an active member of. Never the public, never ordinary teammates."""
    if not user.is_authenticated:
        return False
    if profile.user_id == user.pk or is_admin(user):
        return True
    teams = profile.memberships.filter(status="active").values("team")
    return _captains_any(user, teams)


def _captains_any(user, teams) -> bool:
    from teams.models import TeamMembership

    return TeamMembership.objects.filter(
        team__in=teams, player__user=user, role="captain", status="active"
    ).exists()
