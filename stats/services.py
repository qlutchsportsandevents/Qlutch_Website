"""Rebuild the cached tables from the ball log. Safe to run any number of times."""

from __future__ import annotations

from django.db import transaction

from accounts.models import PlayerProfile
from matches.engine_io import match_state, result_for
from matches.models import Innings, Match
from matches.sport_io import sets_and_points
from scoring import MatchState, ResultKind
from scoring.mvp import MvpWeights, mvp_points
from scoring.scorecard import dismissal_text, economy, overs_text, player_match_lines
from scoring.standings import (
    InningsFigure,
    MatchRecord,
    Outcome,
    compute_standings,
    match_record,
)
from sports.tables import Result, table
from tournaments.models import Group

from .models import InningsSummary, PlayerMatchStats, TeamStanding

FINAL_STATUSES = (Match.Status.COMPLETED, Match.Status.ABANDONED)


def _names(match: Match) -> dict[int, str]:
    ids = match.squad.values_list("player_id", flat=True)
    return dict(PlayerProfile.objects.filter(pk__in=ids).values_list("pk", "display_name"))


@transaction.atomic
def rebuild_match_stats(match: Match, state: MatchState | None) -> None:
    """Replace this match's Innings, InningsSummary and PlayerMatchStats rows."""
    match.innings.all().delete()  # cascades to InningsSummary
    match.player_stats.all().delete()
    if state is None:
        return
    names = _names(match)

    def name(pid) -> str:
        return names.get(pid, str(pid))

    bpo = state.rules.balls_per_over
    positions: dict[int, int] = {}
    for inn in state.innings:
        row = Innings.objects.create(
            match=match,
            number=inn.number,
            is_super_over=inn.is_super_over,
            batting_team_id=inn.batting_team,
            bowling_team_id=inn.bowling_team,
            target=inn.target,
            is_complete=inn.complete,
            end_reason=inn.end_reason.value if inn.end_reason else "",
        )
        InningsSummary.objects.create(
            innings=row,
            runs=inn.runs,
            wickets=inn.wickets,
            legal_balls=inn.legal_balls,
            extras={
                "wides": inn.extras.wides,
                "no_balls": inn.extras.no_balls,
                "byes": inn.extras.byes,
                "leg_byes": inn.extras.leg_byes,
                "penalties": inn.extras.penalties,
                "total": inn.extras.total,
            },
            batting=[
                {
                    "player": b.player,
                    "position": b.position,
                    "runs": b.runs,
                    "balls": b.balls,
                    "fours": b.fours,
                    "sixes": b.sixes,
                    "status": b.status.value,
                    "dismissal": dismissal_text(b, name),
                }
                for b in inn.batters.values()
            ],
            bowling=[
                {
                    "player": bw.player,
                    "overs": overs_text(bw.legal_balls, bpo),
                    "legal_balls": bw.legal_balls,
                    "runs": bw.runs,
                    "wickets": bw.wickets,
                    "maidens": bw.maidens,
                    "dots": bw.dots,
                    "wides": bw.wides,
                    "no_balls": bw.no_balls,
                    "economy": str(economy(bw.runs, bw.legal_balls, bpo) or ""),
                }
                for bw in inn.bowlers.values()
            ],
            fall_of_wickets=[
                {
                    "number": f.number,
                    "runs": f.runs,
                    "player": f.player,
                    "overs": overs_text(f.legal_balls, bpo),
                }
                for f in inn.fall_of_wickets
            ],
            partnerships=[
                {
                    "batters": list(p.batters),
                    "runs": p.runs,
                    "balls": p.balls,
                    "contributions": {str(k): v for k, v in p.contributions.items()},
                    "ended_by_wicket": p.ended_by_wicket,
                }
                for p in inn.partnerships
            ],
            overs=[
                {
                    "number": o.number + 1,
                    "bowlers": o.bowlers,
                    "runs": o.runs,
                    "wickets": o.wickets,
                    "marks": o.marks,
                    "score": o.score,
                    "wickets_total": o.wickets_total,
                }
                for o in inn.overs
            ],
        )
        if not inn.is_super_over:
            for b in inn.batters.values():
                positions[b.player] = b.position

    dismissals = {
        b.player: dismissal_text(b, name)
        for inn in state.innings
        if not inn.is_super_over
        for b in inn.batters.values()
    }
    weights = match.tournament.rules_or_default.mvp() if match.tournament else MvpWeights()
    rows = []
    for line in player_match_lines(state).values():
        mvp = mvp_points(line, weights)
        rows.append(
            PlayerMatchStats(
                match=match,
                player_id=line.player,
                team_id=line.team,
                tournament_id=match.tournament_id,
                batted=line.batted,
                batting_position=positions.get(line.player),
                runs=line.runs,
                balls=line.balls,
                fours=line.fours,
                sixes=line.sixes,
                out=line.out,
                dismissal_text=dismissals.get(line.player, ""),
                legal_balls_bowled=line.legal_balls_bowled,
                runs_conceded=line.runs_conceded,
                wickets=line.wickets,
                dots=line.dots_bowled,
                maidens=line.maidens,
                wides=line.wides,
                no_balls=line.no_balls,
                catches=line.catches,
                stumpings=line.stumpings,
                run_outs_direct=line.run_outs_direct,
                run_outs_assist=line.run_outs_assist,
                mvp_points=mvp.total,
            )
        )
    PlayerMatchStats.objects.bulk_create(rows)


def table_record(match: Match) -> MatchRecord | None:
    """The points-table record for a finished match, or None if it is not final yet."""
    if match.status not in FINAL_STATUSES:
        return None
    a, b = match.team_a_id, match.team_b_id
    if match.result_type == Match.ResultType.AWARDED:
        # Points for the winner; zero runs and balls so NRR is untouched.
        empty = InningsFigure(0, 0, False)
        return MatchRecord(a, b, Outcome.WIN, match.winner_id, empty, empty)
    if match.imported_scores and match.result_type == Match.ResultType.WIN:
        # Scored elsewhere and imported: no ball log, just the two final scores.
        rules = match.tournament.rules_or_default if match.tournament_id else None
        quota = (rules.overs_per_innings * rules.balls_per_over) if rules else 36
        figures = {
            key: InningsFigure(inn["runs"], inn["balls"], bool(inn.get("all_out")))
            for key, inn in match.imported_scores.items()
            if key in ("a", "b")
        }
        return MatchRecord(a, b, Outcome.WIN, match.winner_id, figures["a"], figures["b"], quota)
    if match.rules_snapshot is None:  # abandoned before the toss
        return MatchRecord(a, b, Outcome.NO_RESULT)
    state = match_state(match)
    result = result_for(match, state)
    if result.kind in (ResultKind.IN_PROGRESS, ResultKind.AWAITING_BOWL_OUT):
        return None
    return match_record(state, result)


def sport_result(match: Match) -> Result:
    """A finished match in any sport but cricket, for the league table."""
    a, b = match.team_a_id, match.team_b_id
    if match.result_type == Match.ResultType.NO_RESULT:
        return Result(a, b, winner=None, counted=False)
    if match.result_type == Match.ResultType.AWARDED:
        return Result(a, b, winner=match.winner_id)
    sets, points = sets_and_points(match)
    return Result(a, b, winner=match.winner_id, score=points, sets=sets)


def _rebuild_sport_standings(group: Group, rules) -> list[TeamStanding]:
    teams = list(group.groupteam_set.order_by("seed", "id").values_list("team_id", flat=True))
    results = [
        sport_result(m) for m in group.matches.filter(status__in=FINAL_STATUSES).order_by("id")
    ]
    for r in results:
        teams += [t for t in (r.a, r.b) if t not in teams]
    rows = table(
        teams,
        results,
        win=rules.points_win,
        draw=rules.points_tie,
        no_result=rules.points_no_result,
        loss=rules.points_loss,
        manual_order=group.manual_order or (),
    )
    group.standings.all().delete()
    return TeamStanding.objects.bulk_create(
        TeamStanding(
            group=group,
            team_id=r.team,
            position=position,
            played=r.played,
            won=r.won,
            lost=r.lost,
            tied=r.drawn,
            no_result=r.no_result,
            points=r.points,
            score_for=r.score_for,
            score_against=r.score_against,
            sets_for=r.sets_for,
            sets_against=r.sets_against,
        )
        for position, r in enumerate(rows, start=1)
    )


@transaction.atomic
def rebuild_standings(group: Group) -> list[TeamStanding]:
    tournament = group.stage.tournament
    rules = tournament.rules_or_default
    if not tournament.is_cricket:
        return _rebuild_sport_standings(group, rules)
    teams = list(group.groupteam_set.order_by("seed", "id").values_list("team_id", flat=True))
    records = []
    for match in group.matches.filter(status__in=FINAL_STATUSES).order_by("id"):
        record = table_record(match)
        if record is None:
            continue
        for t in (record.team_a, record.team_b):
            if t not in teams:
                teams.append(t)
        records.append(record)
    rows = compute_standings(
        teams,
        records,
        rules.points_system(),
        balls_per_over=rules.balls_per_over,
        manual_order=group.manual_order or (),
    )
    group.standings.all().delete()
    return TeamStanding.objects.bulk_create(
        TeamStanding(
            group=group,
            team_id=r.team,
            position=r.position,
            played=r.played,
            won=r.won,
            lost=r.lost,
            tied=r.tied,
            no_result=r.no_result,
            points=r.points,
            runs_for=r.runs_for,
            balls_faced=r.balls_faced,
            runs_against=r.runs_against,
            balls_bowled=r.balls_bowled,
            nrr=r.nrr_display,
        )
        for r in rows
    )
