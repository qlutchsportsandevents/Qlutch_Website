"""Who may do what. One module, used by the web views and (later) the API alike.

Roles (plan section 6.1):
* Admin: staff, or in the "Qlutch admin" group. Full control.
* Organiser: a member of the organiser behind a tournament. Runs that organiser's
  tournaments, matches and event teams, and nobody else's. Nothing while suspended.
* Quick match maker: scores and deletes the match they made.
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


def organises(user, organiser) -> bool:
    """Works for this organiser, which isn't suspended."""
    if not user.is_authenticated or organiser is None or not organiser.is_active:
        return False
    return organiser.members.filter(user=user).exists()


def can_run(user, tournament) -> bool:
    """Everything on a tournament's staff pages. Qlutch's own tournaments: admins only."""
    if tournament is None:
        return is_admin(user)
    return is_admin(user) or organises(user, tournament.organiser)


def runs_events(user) -> bool:
    """Has staff pages at all: an admin, or someone who works for an active organiser."""
    if not user.is_authenticated:
        return False
    return is_admin(user) or user.organising.filter(organiser__is_active=True).exists()


def owns_organiser(user, organiser) -> bool:
    """May say who else works for them."""
    return is_admin(user) or (
        organises(user, organiser) and organiser.members.filter(user=user, role="owner").exists()
    )


def can_score(user, match) -> bool:
    """Record the toss, pick XIs (as the scorer), score, and undo in this match."""
    if not user.is_authenticated:
        return False
    if is_admin(user):
        return True
    if match.hidden:
        return False
    if match.tournament_id:
        organiser = match.tournament.organiser
        if organiser is not None and not organiser.is_active:
            return False
        if organises(user, organiser):
            return True
    elif match.created_by_id == user.pk:
        return True
    if match.scorers.filter(user=user, active=True).exists():
        return True
    return bool(
        match.tournament_id and match.tournament.scorers.filter(user=user, active=True).exists()
    )


def scorer_matches(user) -> Q:
    """Filter for the matches this user was given to score (one by one or by tournament),
    made themselves, or organises. The same people as `can_score`, admins aside.

    Spans several relations, so use it with `.distinct()`.
    """
    given = Q(scorers__user=user, scorers__active=True) | Q(
        tournament__scorers__user=user, tournament__scorers__active=True
    )
    made = Q(tournament=None, created_by=user)
    organised = Q(tournament__organiser__members__user=user)
    suspended = Q(tournament__organiser__is_active=False)
    return (given | made | organised) & ~suspended & Q(hidden=False)


def is_captain(user, team) -> bool:
    if not user.is_authenticated or team is None:
        return False
    return team.memberships.filter(player__user=user, role="captain", status="active").exists()


def can_manage_team(user, team) -> bool:
    """Invites, members and captaincy: the captain, an admin, or the organiser whose event
    the team was made for."""
    return is_admin(user) or is_captain(user, team) or organises(user, team.organiser)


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
