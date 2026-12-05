"""Who may do what. One module, used by the web views and (later) the API alike.

Roles (plan section 6.1):
* Admin: staff, or in the "Qlutch admin" group. Full control.
* Scorer: an active ScorerAssignment for the match.
* Captain: an active captain membership of the team.
* Player: owns their profile. Viewer: anyone, read-only.
"""

from __future__ import annotations

ADMIN_GROUP = "Qlutch admin"


def is_admin(user) -> bool:
    if not user.is_authenticated:
        return False
    return user.is_staff or user.groups.filter(name=ADMIN_GROUP).exists()


def can_score(user, match) -> bool:
    """Record the toss, pick XIs (as the scorer), score, and undo in this match."""
    if not user.is_authenticated:
        return False
    return is_admin(user) or match.scorers.filter(user=user, active=True).exists()


def is_captain(user, team) -> bool:
    if not user.is_authenticated or team is None:
        return False
    return team.memberships.filter(player__user=user, role="captain", status="active").exists()
