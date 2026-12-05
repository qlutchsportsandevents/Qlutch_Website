"""Read-side helpers: display marks, rates, dismissal text, and per-player match lines.

Nothing here changes state. Names are resolved through a `name` callable so the engine
can keep working with plain player ids.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from .events import BallEvent, EventKind, PlayerId, TeamId
from .rules import Extra, Rules, WicketType
from .state import BatterLine, BatterStatus, InningsState, MatchState

TWO_PLACES = Decimal("0.01")


def ball_mark(ev: BallEvent, rules: Rules) -> str:
    """Short mark for over-by-over strips: "0", "4", "1wd", "nb6", "2b", "1lb", "W", "1+W"."""
    if ev.kind is not EventKind.DELIVERY:
        return ""
    if ev.extra is Extra.WIDE:
        base = f"{rules.wide_runs + ev.extra_runs}wd"
    elif ev.extra is Extra.NO_BALL:
        if ev.runs:
            base = f"nb{ev.runs}"
        elif ev.extra_runs:
            suffix = "b" if ev.no_ball_extra is Extra.BYE else "lb"
            base = f"nb{ev.extra_runs}{suffix}"
        else:
            base = "nb"
    elif ev.extra is Extra.BYE:
        base = f"{ev.extra_runs}b"
    elif ev.extra is Extra.LEG_BYE:
        base = f"{ev.extra_runs}lb"
    else:
        base = str(ev.runs)
    if ev.wicket is None:
        return base
    return "W" if base == "0" else f"{base}+W"


def overs_text(legal_balls: int, balls_per_over: int = 6) -> str:
    """33 balls -> "5.3"; 36 -> "6"."""
    overs, balls = divmod(legal_balls, balls_per_over)
    return f"{overs}.{balls}" if balls else str(overs)


def _ratio(numerator: int, denominator: int, scale: int) -> Decimal | None:
    if denominator == 0:
        return None
    value = Decimal(numerator * scale) / Decimal(denominator)
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def strike_rate(runs: int, balls: int) -> Decimal | None:
    return _ratio(runs, balls, 100)


def economy(runs: int, legal_balls: int, balls_per_over: int = 6) -> Decimal | None:
    return _ratio(runs, legal_balls, balls_per_over)


def run_rate(runs: int, legal_balls: int, balls_per_over: int = 6) -> Decimal | None:
    return _ratio(runs, legal_balls, balls_per_over)


def required_run_rate(inn: InningsState, balls_per_over: int = 6) -> Decimal | None:
    if inn.target is None or inn.complete:
        return None
    return run_rate(inn.runs_needed or 0, inn.balls_remaining, balls_per_over)


_SIMPLE_DISMISSALS = {
    WicketType.OBSTRUCTING_FIELD: "obstructing the field",
    WicketType.HIT_BALL_TWICE: "hit the ball twice",
    WicketType.TIMED_OUT: "timed out",
    WicketType.RETIRED_HURT: "retired hurt",
    WicketType.RETIRED_NOT_OUT: "retired not out",
    WicketType.RETIRED_OUT: "retired out",
}


def dismissal_text(line: BatterLine, name: Callable[[PlayerId], str] = str) -> str:
    w = line.wicket
    if w is None:
        return "not out" if line.status is BatterStatus.BATTING else ""
    bowler = name(line.bowler) if line.bowler is not None else ""
    fielder = name(w.fielders[0]) if w.fielders else ""
    match w.kind:
        case WicketType.BOWLED:
            return f"b {bowler}"
        case WicketType.LBW:
            return f"lbw b {bowler}"
        case WicketType.HIT_WICKET:
            return f"hit wicket b {bowler}"
        case WicketType.STUMPED:
            return f"st {fielder} b {bowler}"
        case WicketType.CAUGHT:
            if w.fielders and w.fielders[0] == line.bowler:
                return f"c & b {bowler}"
            return f"c {fielder} b {bowler}"
        case WicketType.RUN_OUT:
            if not w.fielders:
                return "run out"
            return f"run out ({'/'.join(name(f) for f in w.fielders)})"
        case _:
            return _SIMPLE_DISMISSALS[w.kind]


@dataclass
class PlayerMatchLine:
    """One player's whole match (regulation innings only; super overs are excluded)."""

    player: PlayerId
    team: TeamId
    batted: bool = False
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    out: bool = False
    legal_balls_bowled: int = 0
    runs_conceded: int = 0
    wickets: int = 0
    dots_bowled: int = 0
    maidens: int = 0
    wides: int = 0
    no_balls: int = 0
    catches: int = 0
    stumpings: int = 0
    run_outs_direct: int = 0
    run_outs_assist: int = 0


def player_match_lines(state: MatchState) -> dict[PlayerId, PlayerMatchLine]:
    """Every player in both XIs, batting + bowling + fielding, for stats and MVP."""
    lines: dict[PlayerId, PlayerMatchLine] = {}
    for sheet in (state.setup.team_a, state.setup.team_b):
        for p in sheet.players:
            lines[p] = PlayerMatchLine(player=p, team=sheet.team)
    for inn in state.innings:
        if inn.is_super_over:
            continue
        for b in inn.batters.values():
            line = lines[b.player]
            line.batted = True
            line.runs += b.runs
            line.balls += b.balls
            line.fours += b.fours
            line.sixes += b.sixes
            line.out = line.out or b.status is BatterStatus.OUT
        for bw in inn.bowlers.values():
            line = lines[bw.player]
            line.legal_balls_bowled += bw.legal_balls
            line.runs_conceded += bw.runs
            line.wickets += bw.wickets
            line.dots_bowled += bw.dots
            line.maidens += bw.maidens
            line.wides += bw.wides
            line.no_balls += bw.no_balls
        for f in inn.fielding.values():
            line = lines[f.player]
            line.catches += f.catches
            line.stumpings += f.stumpings
            line.run_outs_direct += f.run_outs_direct
            line.run_outs_assist += f.run_outs_assist
    return lines
