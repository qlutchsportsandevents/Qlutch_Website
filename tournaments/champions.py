"""Who won a finished tournament, read from the results rather than typed in.

A tournament with a final is won by the final's winner. A plain league (no knockout) is
won by the team on top of its table. Anything else, such as groups that never reached a
final, has no champion on record.
"""

from __future__ import annotations

from dataclasses import dataclass

from matches.models import Match
from stats.models import TeamStanding

from .models import Award, Stage, Tournament


@dataclass
class Champion:
    tournament: Tournament
    team: object  # teams.Team
    mvp: Award | None


def champion_team(tournament: Tournament):
    """The winning team of a completed tournament, or None if there isn't one on record."""
    if tournament.status != Tournament.Status.COMPLETED:
        return None
    final = (
        Match.objects.filter(tournament=tournament, stage__kind=Stage.Kind.FINAL)
        .select_related("winner")
        .first()
    )
    if final is not None:
        return final.winner if final.status == Match.Status.COMPLETED else None
    if tournament.stages.exclude(kind=Stage.Kind.LEAGUE).exists():
        return None
    leagues = TeamStanding.objects.filter(
        group__stage__tournament=tournament, group__stage__kind=Stage.Kind.LEAGUE
    )
    if leagues.values("group").distinct().count() != 1:
        return None
    top = leagues.filter(position=1).select_related("team").first()
    return top.team if top else None


def recent_champions(limit: int = 6) -> list[Champion]:
    """Champions of the latest completed public tournaments, newest first."""
    finished = Tournament.objects.filter(
        is_public=True, status=Tournament.Status.COMPLETED, organiser=None
    ).order_by("-ends_on", "-starts_on", "-pk")
    found = []
    for t in finished[: limit * 2]:
        team = champion_team(t)
        if team is None:
            continue
        mvp = (
            Award.objects.filter(tournament=t, kind=Award.Kind.PLAYER_OF_TOURNAMENT)
            .select_related("player")
            .first()
        )
        found.append(Champion(t, team, mvp))
        if len(found) == limit:
            break
    return found
