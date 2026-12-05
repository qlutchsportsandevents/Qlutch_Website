"""Test data builders and a scorer that drives the real services, like the scorer UI will."""

from __future__ import annotations

import uuid
from dataclasses import replace
from typing import Any

from accounts.models import PlayerProfile, User
from matches import services
from matches.engine_io import match_state
from matches.models import Match
from scoring import BallEvent, Extra, MatchState, Wicket, WicketType, next_ball
from teams.models import Team, TeamMembership
from tournaments.models import Group, GroupTeam, Registration, Stage, Tournament, TournamentRules

_counter = iter(range(1, 1_000_000))


def make_user(email: str | None = None, **kw) -> User:
    return User.objects.create_user(email or f"user{next(_counter)}@example.com", **kw)


def make_player(name: str | None = None, *, with_user: bool = True) -> PlayerProfile:
    n = next(_counter)
    return PlayerProfile.objects.create(
        display_name=name or f"Player {n}",
        user=make_user(f"p{n}@example.com") if with_user else None,
    )


def make_team(name: str, players: int = 7) -> tuple[Team, list[PlayerProfile]]:
    team = Team.objects.create(name=name)
    squad = [make_player(f"{name} {i}") for i in range(1, players + 1)]
    for i, p in enumerate(squad):
        TeamMembership.objects.create(
            team=team,
            player=p,
            role=TeamMembership.Role.CAPTAIN if i == 0 else TeamMembership.Role.PLAYER,
        )
    return team, squad


def make_tournament(name: str = "Qlutch Cup", **rules: Any) -> Tournament:
    t = Tournament.objects.create(name=name)
    TournamentRules.objects.create(tournament=t, **rules)
    return t


def register(tournament: Tournament, team: Team, squad: list[PlayerProfile]) -> Registration:
    reg = Registration.objects.create(
        tournament=tournament, team=team, status=Registration.Status.APPROVED
    )
    reg.squad.set(squad)
    return reg


def make_group(tournament: Tournament, teams: list[Team], name: str = "A") -> Group:
    stage = Stage.objects.create(tournament=tournament, kind=Stage.Kind.LEAGUE, name="League")
    group = Group.objects.create(stage=stage, name=name)
    for seed, team in enumerate(teams, start=1):
        GroupTeam.objects.create(group=group, team=team, seed=seed)
    return group


def make_match(
    a: tuple[Team, list[PlayerProfile]],
    b: tuple[Team, list[PlayerProfile]],
    *,
    tournament: Tournament | None = None,
    group: Group | None = None,
    **kw: Any,
) -> Match:
    """A match with both XIs picked (whole squads, in order)."""
    match = Match.objects.create(
        team_a=a[0],
        team_b=b[0],
        tournament=tournament,
        group=group,
        stage=group and group.stage,
        **kw,
    )
    for team, squad in (a, b):
        services.select_squad(match, team.pk, [p.pk for p in squad])
    return match


def start(match: Match, batting_first: Team) -> Match:
    services.start_match(match, toss_winner_id=batting_first.pk, decision="bat")
    match.refresh_from_db()
    return match


class Scorer:
    """Records events through `services.record_ball`, filling in who is where from the
    engine's `next_ball`, the way the scorer screen will."""

    def __init__(self, match: Match, user: User | None = None):
        self.match = match
        self.user = user

    @property
    def state(self) -> MatchState:
        return match_state(self.match)

    def event(self, **kw: Any) -> BallEvent:
        nb = next_ball(self.state)
        assert nb is not None, "match is finished"
        pool = list(nb.available_batters)
        striker = kw.pop("striker", None) or nb.striker or pool.pop(0)
        if striker in pool:
            pool.remove(striker)
        non_striker = kw.pop("non_striker", nb.non_striker)
        if non_striker is None and not nb.alone:
            non_striker = pool.pop(0)
        bowler = kw.pop("bowler", None) or nb.bowler or self._pick_bowler(nb.eligible_bowlers)
        return BallEvent(striker=striker, non_striker=non_striker, bowler=bowler, **kw)

    def _pick_bowler(self, eligible: tuple) -> int:
        inn = self.state.current
        return min(
            eligible,
            key=lambda b: (
                inn.bowlers[b].legal_balls if b in inn.bowlers else 0,
                inn.bowling_lineup.index(b),
            ),
        )

    def push(self, ev: BallEvent, ball_id: uuid.UUID | None = None):
        return services.record_ball(
            self.match,
            ev,
            ball_id=ball_id or uuid.uuid4(),
            expected_seq=self.match.balls.count(),
            by=self.user,
        )

    def ball(self, runs: int = 0, **kw: Any):
        return self.push(self.event(runs=runs, **kw))

    def four(self, **kw: Any):
        return self.ball(4, boundary=True, **kw)

    def six(self, **kw: Any):
        return self.ball(6, boundary=True, **kw)

    def dots(self, n: int) -> None:
        for _ in range(n):
            self.ball(0)

    def wide(self, extra_runs: int = 0):
        return self.ball(extra=Extra.WIDE, extra_runs=extra_runs)

    def out(self, kind: WicketType = WicketType.BOWLED, fielders: tuple = ()):
        ev = self.event()
        return self.push(replace(ev, wicket=Wicket(kind, ev.striker, fielders=tuple(fielders))))
