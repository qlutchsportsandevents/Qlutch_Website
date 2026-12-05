"""The scoring engine: a fold over ball events.

    state = replay(setup, events)            # read path: lenient
    state = apply(state, event)              # write path: strict, raises ScoringError

Ball events are the only source of truth. Every total is derived here, so undo is
"drop the last event and replay", and correcting any past ball is "replace it and
replay". Two modes, because a rule tightened later must never stop an old scorecard
from rendering:

* STRICT (recording a ball): any issue raises `ScoringError`.
* REPLAY (reading the log back): issues are recorded on `state.violations` and the
  event is applied anyway, unless it is impossible to apply (a fatal issue).
"""

from __future__ import annotations

import copy
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from . import errors as E
from .errors import Issue, ScoringError
from .events import BallEvent, End, EventKind, MatchSetup, PenaltyTo, PlayerId, TeamId, Wicket
from .rules import (
    BOWLER_CREDITED,
    FIELDER_REQUIRED,
    MAX_RUNS_PER_COMPONENT,
    NOT_A_TEAM_WICKET,
    ON_DELIVERY,
    RETIREMENTS,
    RUNS_MAY_COUNT,
    STRIKER_ONLY,
    VALID_OFF_NO_BALL,
    VALID_OFF_WIDE,
    VALID_ON_FREE_HIT,
    Extra,
    Rules,
    TieHandling,
    WicketType,
)
from .scorecard import ball_mark
from .state import (
    BatterLine,
    BatterStatus,
    BowlerLine,
    DeliveryRecord,
    FallOfWicket,
    FieldingLine,
    InningsEnd,
    InningsState,
    InningsStatus,
    MatchState,
    OverSummary,
    Partnership,
    Violation,
)


class Mode(StrEnum):
    STRICT = "strict"
    REPLAY = "replay"


# --- Public API ------------------------------------------------------------------------


def new_match(setup: MatchSetup) -> MatchState:
    state = MatchState(setup=setup)
    _open_innings(state, number=1, batting_team=setup.batting_first, target=None, super_over=False)
    return state


def apply(state: MatchState, event: BallEvent, *, mode: Mode = Mode.STRICT) -> MatchState:
    """Return a new state with `event` applied. The input state is not modified."""
    new_state = copy.deepcopy(state)
    _apply_in_place(new_state, event, mode)
    return new_state


def replay(
    setup: MatchSetup, events: Iterable[BallEvent], *, mode: Mode = Mode.REPLAY
) -> MatchState:
    state = new_match(setup)
    for event in events:
        _apply_in_place(state, event, mode)
    return state


def validate(state: MatchState, event: BallEvent) -> list[Issue]:
    """Everything wrong with `event` given `state`. Empty list means it's legal."""
    if state.finished:
        return [Issue(E.MATCH_COMPLETE, "The match is over; no more balls can be added.", True)]
    inn = state.current
    if event.kind is EventKind.DELIVERY:
        return _validate_delivery(state.rules, inn, event)
    if event.kind is EventKind.RETIREMENT:
        return _validate_retirement(inn, event)
    if event.kind is EventKind.TIMED_OUT:
        return _validate_timed_out(state.rules, inn, event)
    return _validate_penalty(event)


def available_batters(inn: InningsState, rules: Rules) -> list[PlayerId]:
    """Batters who could walk in now: never batted, then retirees allowed back."""
    at_crease = {inn.striker, inn.non_striker}
    fresh = [p for p in inn.batting_lineup if p not in inn.batters]
    returning = []
    if rules.retired_may_return:
        returning = [
            line.player
            for line in inn.batters.values()
            if line.status is BatterStatus.RETIRED
            and line.player not in at_crease
            and (not line.retired_by_rule or not fresh)
        ]
    return fresh + returning


@dataclass(frozen=True, slots=True)
class NextBall:
    """What the scorer screen needs to set up the next delivery."""

    innings: int
    striker: PlayerId | None
    non_striker: PlayerId | None
    vacancies: tuple[str, ...]
    alone: bool
    available_batters: tuple[PlayerId, ...]
    new_over: bool
    bowler: PlayerId | None
    eligible_bowlers: tuple[PlayerId, ...]
    free_hit: bool
    target: int | None
    runs_needed: int | None
    balls_remaining: int


def next_ball(state: MatchState) -> NextBall | None:
    if state.finished:
        return None
    inn = state.current
    rules = state.rules
    new_over = inn.deliveries_this_over == 0
    eligible = eligible_bowlers(inn, rules) if new_over else (inn.current_bowler,)
    return NextBall(
        innings=inn.number,
        striker=inn.striker,
        non_striker=inn.non_striker,
        vacancies=tuple(inn.vacancies),
        alone=inn.alone,
        available_batters=tuple(available_batters(inn, rules)),
        new_over=new_over,
        bowler=None if new_over else inn.current_bowler,
        eligible_bowlers=eligible,
        free_hit=inn.free_hit,
        target=inn.target,
        runs_needed=inn.runs_needed,
        balls_remaining=inn.balls_remaining,
    )


# --- Validation --------------------------------------------------------------------------


def _validate_delivery(rules: Rules, inn: InningsState, ev: BallEvent) -> list[Issue]:
    if ev.striker is None or ev.bowler is None:
        return [Issue(E.MISSING_PLAYER, "Choose the striker and the bowler.", True)]
    issues: list[Issue] = []
    if ev.striker == ev.non_striker:
        issues.append(Issue(E.SAME_BATTER, "The striker and non-striker must be different."))
    for p in (ev.striker, ev.non_striker):
        if p is not None and p not in inn.batting_lineup:
            issues.append(Issue(E.NOT_IN_BATTING_XI, f"{p} is not in the batting XI."))
    issues += _validate_crease(rules, inn, ev)
    issues += _validate_bowler(rules, inn, ev)
    issues += _validate_runs(ev)
    if ev.wicket is not None:
        issues += _validate_delivery_wicket(inn, ev)
    if ev.penalty_runs:
        issues.append(Issue(E.INVALID_PENALTY, "Record penalty runs as a separate penalty."))
    return issues


def _validate_crease(rules: Rules, inn: InningsState, ev: BallEvent) -> list[Issue]:
    available = available_batters(inn, rules)
    if inn.alone:
        if ev.non_striker is not None:
            return [Issue(E.CREASE_MISMATCH, "Only one batter is left; they bat alone.")]
        if inn.striker is not None and ev.striker != inn.striker:
            return [Issue(E.CREASE_MISMATCH, f"{inn.striker} is the last batter and must face.")]
        if inn.striker is None and ev.striker not in available:
            return [Issue(E.BATTER_NOT_AVAILABLE, f"{ev.striker} cannot bat now.")]
        return []
    if ev.non_striker is None:
        return [Issue(E.CREASE_MISMATCH, "Choose the non-striker.")]
    given = (ev.striker, ev.non_striker)
    at_crease = [p for p in (inn.striker, inn.non_striker) if p is not None]
    for p in at_crease:
        if p not in given:
            return [Issue(E.CREASE_MISMATCH, f"{p} is still batting and must be one of the two.")]
    issues = []
    for p in given:
        if p not in at_crease and p in inn.batting_lineup and p not in available:
            issues.append(
                Issue(E.BATTER_NOT_AVAILABLE, f"{p} cannot bat now (out, or not allowed back yet).")
            )
    return issues


def eligible_bowlers(inn: InningsState, rules: Rules) -> tuple[PlayerId, ...]:
    """Who may bowl a new over. If the laws leave nobody (tiny XIs, shared overs),
    relax the quota first, then the no-consecutive-overs rule, rather than deadlock."""
    lineup = inn.bowling_lineup
    strict = tuple(b for b in lineup if b not in inn.barred_bowlers and _under_quota(inn, rules, b))
    if strict:
        return strict
    return tuple(b for b in lineup if b not in inn.barred_bowlers) or lineup


def _under_quota(inn: InningsState, rules: Rules, bowler: PlayerId) -> bool:
    quota = None if inn.is_super_over else rules.max_overs_per_bowler
    if quota is None:
        return True
    bowled = inn.bowlers[bowler].legal_balls if bowler in inn.bowlers else 0
    return bowled + rules.balls_per_over <= quota * rules.balls_per_over


def _validate_bowler(rules: Rules, inn: InningsState, ev: BallEvent) -> list[Issue]:
    b = ev.bowler
    if b not in inn.bowling_lineup:
        return [Issue(E.NOT_IN_BOWLING_XI, f"{b} is not in the fielding XI.")]
    if inn.deliveries_this_over > 0:  # mid-over
        if b == inn.current_bowler:
            return []
        if not ev.bowler_replaced:
            return [
                Issue(
                    E.BOWLER_MID_OVER,
                    f"{inn.current_bowler} is bowling this over. Mark the bowler as replaced "
                    "if they cannot continue.",
                )
            ]
        others = [p for p in inn.bowling_lineup if p != inn.current_bowler]
        allowed = [p for p in others if p not in inn.barred_bowlers] or others
        if b not in allowed:
            return [Issue(E.BOWLER_CONSECUTIVE, f"{b} bowled the previous over.")]
        return []
    if b in eligible_bowlers(inn, rules):
        return []
    if b in inn.barred_bowlers:
        return [Issue(E.BOWLER_CONSECUTIVE, f"{b} bowled the previous over.")]
    return [Issue(E.BOWLER_QUOTA, f"{b} has used their {rules.max_overs_per_bowler} over quota.")]


def _validate_runs(ev: BallEvent) -> list[Issue]:
    issues = []
    limit = MAX_RUNS_PER_COMPONENT
    if not (0 <= ev.runs <= limit and 0 <= ev.extra_runs <= limit):
        issues.append(Issue(E.INVALID_RUNS, f"Runs must be between 0 and {limit}."))
    extra = ev.extra
    if extra is Extra.NONE and ev.extra_runs:
        issues.append(
            Issue(E.INVALID_EXTRA, "Extra runs need a type: wide, no-ball, bye or leg-bye.")
        )
    if extra in (Extra.WIDE, Extra.BYE, Extra.LEG_BYE) and ev.runs:
        issues.append(Issue(E.INVALID_RUNS, f"No runs off the bat on a {extra.replace('_', '-')}."))
    if extra in (Extra.BYE, Extra.LEG_BYE) and not ev.extra_runs:
        issues.append(Issue(E.INVALID_EXTRA, "A bye or leg-bye needs at least one run."))
    if extra is Extra.NO_BALL:
        if ev.runs and ev.extra_runs:
            issues.append(
                Issue(E.INVALID_RUNS, "On a no-ball, record runs off the bat or byes, not both.")
            )
        if ev.no_ball_extra not in (Extra.BYE, Extra.LEG_BYE):
            issues.append(Issue(E.INVALID_EXTRA, "Runs off a no-ball are byes or leg-byes."))
    if ev.boundary:
        from_bat = ev.runs > 0
        running = ev.runs if from_bat else ev.extra_runs
        if running not in ((4, 6) if from_bat else (4,)):
            issues.append(
                Issue(E.INVALID_BOUNDARY, "A boundary is 4 or 6 off the bat, or 4 extras.")
            )
    return issues


def _validate_delivery_wicket(inn: InningsState, ev: BallEvent) -> list[Issue]:
    w = ev.wicket
    assert w is not None
    kind = w.kind
    label = kind.replace("_", " ")
    if kind not in ON_DELIVERY:
        return [
            Issue(E.WICKET_NOT_ALLOWED, f"Record {label} on its own, not as part of a delivery.")
        ]
    issues = []
    if ev.extra is Extra.WIDE and kind not in VALID_OFF_WIDE:
        issues.append(Issue(E.WICKET_NOT_ALLOWED, f"A batter can't be out {label} off a wide."))
    if ev.extra is Extra.NO_BALL and kind not in VALID_OFF_NO_BALL:
        issues.append(Issue(E.WICKET_NOT_ALLOWED, f"A batter can't be out {label} off a no-ball."))
    elif inn.free_hit and kind not in VALID_ON_FREE_HIT:
        issues.append(
            Issue(
                E.WICKET_NOT_ALLOWED,
                "Free hit: only run out, obstructing the field or hitting the ball twice.",
            )
        )
    if kind in STRIKER_ONLY and w.player_out != ev.striker:
        issues.append(Issue(E.WICKET_WRONG_BATTER, f"Only the striker can be out {label}."))
    elif w.player_out not in (ev.striker, ev.non_striker):
        issues.append(Issue(E.WICKET_WRONG_BATTER, f"{w.player_out} is not batting."))
    if kind not in RUNS_MAY_COUNT and (ev.runs or ev.extra_runs or ev.boundary):
        issues.append(Issue(E.WICKET_WITH_RUNS, f"No runs can be scored when out {label}."))
    if kind in FIELDER_REQUIRED and not w.fielders:
        who = "took the catch" if kind is WicketType.CAUGHT else "made the stumping"
        issues.append(Issue(E.FIELDER_REQUIRED, f"Choose who {who}."))
    for f in w.fielders:
        if f not in inn.bowling_lineup:
            issues.append(Issue(E.FIELDER_NOT_IN_XI, f"{f} is not in the fielding XI."))
    return issues


def _validate_retirement(inn: InningsState, ev: BallEvent) -> list[Issue]:
    w = ev.wicket
    if w is None or w.kind not in RETIREMENTS:
        return [
            Issue(
                E.INVALID_RETIREMENT,
                "Choose retired hurt, retired not out or retired out.",
                True,
            )
        ]
    if w.player_out is None or w.player_out not in (inn.striker, inn.non_striker):
        return [Issue(E.INVALID_RETIREMENT, f"{w.player_out} is not at the crease.", True)]
    return []


def _validate_timed_out(rules: Rules, inn: InningsState, ev: BallEvent) -> list[Issue]:
    w = ev.wicket
    if w is None or w.kind is not WicketType.TIMED_OUT:
        return [Issue(E.INVALID_TIMED_OUT, "A timed-out event needs a timed-out wicket.", True)]
    if not inn.vacancies:
        return [Issue(E.INVALID_TIMED_OUT, "Both batters are in; nobody can be timed out.", True)]
    if w.player_out not in available_batters(inn, rules):
        return [Issue(E.INVALID_TIMED_OUT, f"{w.player_out} is not the incoming batter.", True)]
    return []


def _validate_penalty(ev: BallEvent) -> list[Issue]:
    if ev.penalty_runs <= 0:
        return [Issue(E.INVALID_PENALTY, "Penalty runs must be more than zero.", True)]
    return []


# --- Mutation ----------------------------------------------------------------------------


def _apply_in_place(state: MatchState, ev: BallEvent, mode: Mode) -> None:
    seq = state.events_seen
    state.events_seen += 1
    issues = validate(state, ev)
    if issues:
        if mode is Mode.STRICT:
            raise ScoringError(issues[0])
        skipped = any(i.fatal for i in issues)
        state.violations.append(Violation(seq=seq, issues=issues, skipped=skipped))
        if skipped:
            return
    inn = state.current
    all_out = False
    if ev.kind is EventKind.DELIVERY:
        all_out = _deliver(state, inn, ev, seq)
    elif ev.kind is EventKind.PENALTY:
        _penalty(state, inn, ev)
    else:  # RETIREMENT or TIMED_OUT
        assert ev.wicket is not None
        _dismiss(inn, ev.wicket, bowler=None)
        all_out = _resolve_vacancies(state.rules, inn)
    _settle(state, all_out)


def _deliver(state: MatchState, inn: InningsState, ev: BallEvent, seq: int) -> bool:
    rules = state.rules
    _place_batters(inn, ev)

    if inn.deliveries_this_over == 0:
        inn.over_bowlers = [ev.bowler]
        inn.overs.append(OverSummary(number=len(inn.overs), bowlers=[ev.bowler]))
    elif ev.bowler not in inn.over_bowlers:
        inn.over_bowlers.append(ev.bowler)
        inn.overs[-1].bowlers.append(ev.bowler)
    inn.current_bowler = ev.bowler
    over = inn.overs[-1]
    bowler = inn.bowlers.setdefault(ev.bowler, BowlerLine(ev.bowler))

    was_free_hit = inn.free_hit
    is_wide = ev.extra is Extra.WIDE
    is_nb = ev.extra is Extra.NO_BALL
    legal = not ((is_wide and rules.wide_rebowl) or (is_nb and rules.no_ball_rebowl))

    bat_runs = 0 if is_wide else ev.runs
    wides = rules.wide_runs + ev.extra_runs if is_wide else 0
    no_balls = rules.no_ball_runs if is_nb else 0
    bye_kind = ev.no_ball_extra if is_nb else ev.extra
    byes = ev.extra_runs if bye_kind is Extra.BYE else 0
    leg_byes = ev.extra_runs if bye_kind is Extra.LEG_BYE else 0
    total = bat_runs + wides + no_balls + byes + leg_byes
    charged = bat_runs + wides + no_balls

    inn.runs += total
    inn.extras.wides += wides
    inn.extras.no_balls += no_balls
    inn.extras.byes += byes
    inn.extras.leg_byes += leg_byes

    striker = inn.batters[ev.striker]
    striker.runs += bat_runs
    if not is_wide:
        striker.balls += 1
        striker.dots += bat_runs == 0
    four = ev.boundary and bat_runs == 4
    six = ev.boundary and bat_runs == 6
    striker.fours += four
    striker.sixes += six

    bowler.runs += charged
    bowler.wides += is_wide
    bowler.no_balls += is_nb
    bowler.fours += four
    bowler.sixes += six
    if legal:
        bowler.legal_balls += 1
        bowler.dots += charged == 0
        inn.legal_balls += 1
        inn.balls_this_over += 1
        over.legal_balls += 1
    inn.deliveries_this_over += 1

    partnership = inn.partnerships[-1]
    partnership.runs += total
    partnership.balls += legal
    partnership.contributions[ev.striker] = partnership.contributions.get(ev.striker, 0) + bat_runs

    over.runs += total
    over.bowler_runs += charged

    crossings = 0 if ev.boundary else bat_runs + ev.extra_runs
    if crossings % 2 and not inn.alone:
        inn.striker, inn.non_striker = inn.non_striker, inn.striker

    wickets_before = inn.wickets
    if ev.wicket is not None:
        _position_run_out(inn, ev.wicket)
        _dismiss(inn, ev.wicket, bowler=ev.bowler)

    inn.free_hit = rules.free_hit and (is_nb or (was_free_hit and is_wide))
    _apply_retire_rule(rules, inn)
    all_out = _resolve_vacancies(rules, inn)

    over.wickets += inn.wickets - wickets_before
    record = DeliveryRecord(
        seq=seq,
        over=over.number,
        ball=inn.balls_this_over,
        legal=legal,
        free_hit=was_free_hit,
        total_runs=total,
        mark=ball_mark(ev, rules),
        score=inn.runs,
        wickets=inn.wickets,
        event=ev,
    )
    inn.deliveries.append(record)
    over.marks.append(record.mark)
    over.score = inn.runs
    over.wickets_total = inn.wickets

    if legal and inn.balls_this_over == rules.balls_per_over:
        _end_over(rules, inn, over)
    return all_out


def _place_batters(inn: InningsState, ev: BallEvent) -> None:
    for p in (ev.striker, ev.non_striker):
        if p is None:
            continue
        line = inn.batters.get(p)
        if line is None:
            inn.batters[p] = BatterLine(p, position=len(inn.batters) + 1)
        elif line.status is not BatterStatus.BATTING:
            line.returned = line.status is BatterStatus.RETIRED
            line.status = BatterStatus.BATTING
            line.wicket = None
    pair = tuple(p for p in (ev.striker, ev.non_striker) if p is not None)
    last = inn.partnerships[-1] if inn.partnerships else None
    if last is None or not last.active or set(last.batters) != set(pair):
        if last is not None:
            last.active = False
        inn.partnerships.append(Partnership(batters=pair, contributions=dict.fromkeys(pair, 0)))
    inn.striker, inn.non_striker = ev.striker, ev.non_striker
    inn.alone = ev.non_striker is None


def _position_run_out(inn: InningsState, w: Wicket) -> None:
    """Put a run-out batter at the end where the wicket was broken."""
    if w.end is None:
        return
    p = w.player_out
    if (w.end is End.STRIKER and inn.non_striker == p) or (
        w.end is End.NON_STRIKER and inn.striker == p
    ):
        inn.striker, inn.non_striker = inn.non_striker, inn.striker


def _dismiss(inn: InningsState, w: Wicket, bowler: PlayerId | None) -> None:
    p = w.player_out
    line = inn.batters.get(p)
    if line is None:  # timed out: never reached the crease
        line = inn.batters[p] = BatterLine(p, position=len(inn.batters) + 1)
    team_wicket = w.kind not in NOT_A_TEAM_WICKET
    line.status = BatterStatus.OUT if team_wicket else BatterStatus.RETIRED
    line.wicket = w
    if w.kind in BOWLER_CREDITED and bowler is not None:
        line.bowler = bowler
        inn.bowlers[bowler].wickets += 1
    _credit_fielders(inn, w)
    if team_wicket:
        inn.wickets += 1
        inn.fall_of_wickets.append(FallOfWicket(inn.wickets, inn.runs, p, inn.legal_balls))
    if inn.striker == p:
        inn.striker = None
    elif inn.non_striker == p:
        inn.non_striker = None
    last = inn.partnerships[-1] if inn.partnerships else None
    if last is not None and last.active and p in last.batters:
        last.active = False
        if team_wicket:
            last.ended_by_wicket = inn.wickets


def _credit_fielders(inn: InningsState, w: Wicket) -> None:
    if not w.fielders:
        return

    def line(p: PlayerId) -> FieldingLine:
        return inn.fielding.setdefault(p, FieldingLine(p))

    if w.kind is WicketType.CAUGHT:
        line(w.fielders[0]).catches += 1
    elif w.kind is WicketType.STUMPED:
        line(w.fielders[0]).stumpings += 1
    elif w.kind is WicketType.RUN_OUT:
        if len(w.fielders) == 1:
            line(w.fielders[0]).run_outs_direct += 1
        else:
            for f in w.fielders:
                line(f).run_outs_assist += 1


def _apply_retire_rule(rules: Rules, inn: InningsState) -> None:
    limit = rules.retire_at_runs
    if limit is None or (inn.target is not None and inn.runs >= inn.target):
        return
    for p in (inn.striker, inn.non_striker):
        if p is None:
            continue
        line = inn.batters[p]
        if line.runs >= limit and not line.returned and available_batters(inn, rules):
            line.retired_by_rule = True
            _dismiss(inn, Wicket(WicketType.RETIRED_NOT_OUT, p), bowler=None)


def _resolve_vacancies(rules: Rules, inn: InningsState) -> bool:
    """After a departure: carry on, bat alone, or all out. Returns True when all out."""
    if inn.max_wickets is not None and inn.wickets >= inn.max_wickets:
        return True
    need = len(inn.vacancies)
    if need == 0:
        return False
    available = available_batters(inn, rules)
    if len(available) >= need:
        return False
    survivors = [p for p in (inn.striker, inn.non_striker) if p is not None]
    if rules.last_batter_bats_alone and len(survivors) + len(available) == 1:
        inn.striker = survivors[0] if survivors else None
        inn.non_striker = None
        inn.alone = True
        return False
    return True


def _end_over(rules: Rules, inn: InningsState, over: OverSummary) -> None:
    if len(over.bowlers) == 1 and over.bowler_runs == 0:
        inn.bowlers[over.bowlers[0]].maidens += 1
    inn.barred_bowlers = (
        frozenset() if rules.allow_consecutive_overs else frozenset(inn.over_bowlers)
    )
    inn.balls_this_over = 0
    inn.deliveries_this_over = 0
    inn.over_bowlers = []
    inn.current_bowler = None
    if not inn.alone:
        inn.striker, inn.non_striker = inn.non_striker, inn.striker


def _penalty(state: MatchState, inn: InningsState, ev: BallEvent) -> None:
    runs = ev.penalty_runs
    if ev.penalty_to is PenaltyTo.BATTING:
        inn.runs += runs
        inn.extras.penalties += runs
        return
    fielding_team = inn.bowling_team
    if inn.number % 2 == 0:  # the fielding side batted first in this pair
        first = state.innings[inn.number - 2]
        first.runs += runs
        first.extras.penalties += runs
        inn.target = first.runs + 1
    else:
        pending = state.pending_penalties
        pending[fielding_team] = pending.get(fielding_team, 0) + runs


def _settle(state: MatchState, all_out: bool) -> None:
    inn = state.current
    if inn.target is not None and inn.runs >= inn.target:
        _close(inn, InningsEnd.TARGET_REACHED)
    elif all_out:
        _close(inn, InningsEnd.ALL_OUT)
    elif inn.legal_balls >= inn.max_legal_balls:
        _close(inn, InningsEnd.OVERS_COMPLETE)
    else:
        return
    _after_innings(state)


def _close(inn: InningsState, reason: InningsEnd) -> None:
    inn.status = InningsStatus.COMPLETE
    inn.end_reason = reason
    inn.free_hit = False


def _after_innings(state: MatchState) -> None:
    inn = state.current
    if inn.number % 2 == 1:
        _open_innings(
            state,
            number=inn.number + 1,
            batting_team=inn.bowling_team,
            target=inn.runs + 1,
            super_over=inn.is_super_over,
        )
        # Penalty runs carried in can reach the target before a ball is bowled.
        _settle(state, all_out=False)
        return
    first = state.innings[inn.number - 2]
    if inn.runs == first.runs and state.rules.tie_handling is TieHandling.SUPER_OVER:
        _open_innings(
            state,
            number=inn.number + 1,
            batting_team=inn.batting_team,  # the side that batted second bats first
            target=None,
            super_over=True,
        )
        return
    state.finished = True


def _open_innings(
    state: MatchState,
    *,
    number: int,
    batting_team: TeamId,
    target: int | None,
    super_over: bool,
) -> None:
    setup, rules = state.setup, state.rules
    bowling_team = setup.other(batting_team)
    overs = rules.super_over_overs if super_over else rules.overs_per_innings
    inn = InningsState(
        number=number,
        batting_team=batting_team,
        bowling_team=bowling_team,
        batting_lineup=setup.sheet(batting_team).players,
        bowling_lineup=setup.sheet(bowling_team).players,
        is_super_over=super_over,
        max_legal_balls=overs * rules.balls_per_over,
        max_wickets=rules.super_over_wickets if super_over else None,
        target=target,
    )
    pending = state.pending_penalties.pop(batting_team, 0)
    inn.runs += pending
    inn.extras.penalties += pending
    state.innings.append(inn)
