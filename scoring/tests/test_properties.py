"""Property-based tests: random matches under random rules must keep every invariant."""

from __future__ import annotations

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from scoring import (
    BallEvent,
    End,
    EventKind,
    Extra,
    PenaltyTo,
    ResultKind,
    Rules,
    ScoringError,
    TieHandling,
    Wicket,
    WicketType,
    match_result,
    next_ball,
    replay,
)
from scoring.state import BatterStatus, InningsState

from .helpers import Sim

W = WicketType

rules_strategy = st.builds(
    Rules,
    overs_per_innings=st.integers(1, 3),
    players_per_side=st.just(7),
    max_overs_per_bowler=st.sampled_from([None, 1, 2]),
    allow_consecutive_overs=st.booleans(),
    wide_runs=st.integers(0, 2),
    wide_rebowl=st.booleans(),
    no_ball_runs=st.integers(0, 2),
    no_ball_rebowl=st.booleans(),
    free_hit=st.booleans(),
    last_batter_bats_alone=st.booleans(),
    retire_at_runs=st.sampled_from([None, 6, 12]),
    retired_may_return=st.booleans(),
    tie_handling=st.sampled_from(list(TieHandling)),
)

action = st.one_of(
    st.tuples(st.just("runs"), st.integers(0, 7), st.booleans()),
    st.tuples(st.just("wide"), st.integers(0, 4), st.booleans()),
    st.tuples(st.just("no_ball"), st.integers(0, 6), st.booleans()),
    st.tuples(
        st.just("no_ball_bye"), st.integers(1, 4), st.sampled_from([Extra.BYE, Extra.LEG_BYE])
    ),
    st.tuples(st.just("bye"), st.integers(1, 4), st.sampled_from([Extra.BYE, Extra.LEG_BYE])),
    st.tuples(
        st.just("out"),
        st.sampled_from([W.BOWLED, W.CAUGHT, W.LBW, W.STUMPED, W.HIT_WICKET, W.HIT_BALL_TWICE]),
        st.sampled_from([Extra.NONE, Extra.WIDE, Extra.NO_BALL]),
    ),
    st.tuples(
        st.just("run_out"),
        st.integers(0, 3),
        st.tuples(st.booleans(), st.sampled_from([None, End.STRIKER, End.NON_STRIKER])),
    ),
    st.tuples(
        st.just("retire"),
        st.sampled_from([W.RETIRED_HURT, W.RETIRED_NOT_OUT, W.RETIRED_OUT]),
        st.booleans(),
    ),
    st.tuples(st.just("penalty"), st.sampled_from([5]), st.sampled_from(list(PenaltyTo))),
    st.tuples(st.just("timed_out"), st.just(0), st.just(None)),
    st.tuples(st.just("swap"), st.just(0), st.just(None)),
    st.tuples(st.just("change_bowler"), st.just(0), st.just(None)),
)


def build_event(sim: Sim, act) -> BallEvent | None:
    kind, a, b = act
    nb = next_ball(sim.state)
    if nb is None:
        return None
    if kind == "penalty":
        return BallEvent(kind=EventKind.PENALTY, penalty_runs=a, penalty_to=b)
    if kind == "retire":
        p = nb.striker if b else nb.non_striker
        return BallEvent(kind=EventKind.RETIREMENT, wicket=Wicket(a, p))
    if kind == "timed_out":
        if not nb.vacancies or not nb.available_batters:
            return None
        p = nb.available_batters[0]
        return BallEvent(kind=EventKind.TIMED_OUT, wicket=Wicket(W.TIMED_OUT, p))
    base = sim.fill()
    if kind == "runs":
        return BallEvent(**_kw(base), runs=a, boundary=b and a in (4, 6))
    if kind == "wide":
        return BallEvent(**_kw(base), extra=Extra.WIDE, extra_runs=a, boundary=b and a == 4)
    if kind == "no_ball":
        return BallEvent(**_kw(base), extra=Extra.NO_BALL, runs=a, boundary=b and a in (4, 6))
    if kind == "no_ball_bye":
        return BallEvent(**_kw(base), extra=Extra.NO_BALL, extra_runs=a, no_ball_extra=b)
    if kind == "bye":
        return BallEvent(**_kw(base), extra=b, extra_runs=a)
    if kind == "out":
        fielders = (sim.inn.bowling_lineup[-1],)
        return BallEvent(**_kw(base), extra=b, wicket=Wicket(a, base.striker, fielders))
    if kind == "run_out":
        striker_out, end = b
        p = base.striker if striker_out or base.non_striker is None else base.non_striker
        return BallEvent(**_kw(base), runs=a, wicket=Wicket(W.RUN_OUT, p, (), end))
    if kind == "swap":
        if base.non_striker is None:
            return None
        kw = _kw(base)
        kw["striker"], kw["non_striker"] = base.non_striker, base.striker
        return BallEvent(**kw)
    # change_bowler: a mid-over replacement, if one is possible
    if nb.new_over:
        return None
    others = [p for p in sim.inn.bowling_lineup if p != nb.bowler]
    return BallEvent(**{**_kw(base), "bowler": others[0]}, bowler_replaced=True)


def _kw(ev: BallEvent) -> dict:
    return {"striker": ev.striker, "non_striker": ev.non_striker, "bowler": ev.bowler}


def check_innings(inn: InningsState, rules: Rules) -> None:
    batter_runs = sum(b.runs for b in inn.batters.values())
    assert inn.runs == batter_runs + inn.extras.total
    bowler_runs = sum(b.runs for b in inn.bowlers.values())
    x = inn.extras
    assert inn.runs == bowler_runs + x.byes + x.leg_byes + x.penalties
    assert sum(b.legal_balls for b in inn.bowlers.values()) == inn.legal_balls
    assert inn.legal_balls <= inn.max_legal_balls
    outs = [b for b in inn.batters.values() if b.status is BatterStatus.OUT]
    assert inn.wickets == len(outs) == len(inn.fall_of_wickets)
    assert inn.wickets <= len(inn.batting_lineup)
    if inn.max_wickets is not None:
        assert inn.wickets <= inn.max_wickets
    assert sum(o.runs for o in inn.overs) == inn.runs - x.penalties
    assert sum(p.runs for p in inn.partnerships) == inn.runs - x.penalties
    faced = sum(1 for d in inn.deliveries if d.event.extra is not Extra.WIDE)
    assert sum(b.balls for b in inn.batters.values()) == faced
    assert sum(b.wickets for b in inn.bowlers.values()) <= inn.wickets
    for p in (inn.striker, inn.non_striker):
        if p is not None:
            assert inn.batters.get(p) is None or inn.batters[p].status is BatterStatus.BATTING
    if not inn.complete:
        assert inn.balls_this_over < rules.balls_per_over
        if inn.target is not None:
            assert inn.runs < inn.target


@settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(rules=rules_strategy, players=st.integers(2, 5), actions=st.lists(action, max_size=80))
def test_random_matches_keep_every_invariant(rules, players, actions):
    sim = Sim(rules, players=players)
    history = [sim.state]
    for act in actions:
        if sim.state.finished:
            break
        ev = build_event(sim, act)
        if ev is None:
            continue
        try:
            sim.push(ev)
        except ScoringError:
            continue
        history.append(sim.state)
        for inn in sim.state.innings:
            check_innings(inn, rules)

    # Replaying the log gives the same state, and every prefix gives the state at that point.
    assert replay(sim.setup, sim.events) == sim.state
    if sim.events:
        assert replay(sim.setup, sim.events[:-1]) == history[-2]
    result = match_result(sim.state)
    if sim.state.finished:
        assert result.kind in (ResultKind.WIN, ResultKind.TIE, ResultKind.AWAITING_BOWL_OUT)
    else:
        assert result.kind is ResultKind.IN_PROGRESS


player = st.sampled_from(["a1", "a2", "a3", "b1", "b2", "b3", None, "zz"])
garbage_event = st.builds(
    BallEvent,
    kind=st.sampled_from(list(EventKind)),
    striker=player,
    non_striker=player,
    bowler=player,
    runs=st.integers(-1, 9),
    boundary=st.booleans(),
    extra=st.sampled_from(list(Extra)),
    extra_runs=st.integers(-1, 9),
    no_ball_extra=st.sampled_from(list(Extra)),
    wicket=st.one_of(
        st.none(),
        st.builds(
            Wicket,
            kind=st.sampled_from(list(WicketType)),
            player_out=player,
            fielders=st.lists(player, max_size=2).map(tuple),
            end=st.sampled_from([None, End.STRIKER, End.NON_STRIKER]),
        ),
    ),
    penalty_runs=st.integers(-1, 6),
    penalty_to=st.sampled_from(list(PenaltyTo)),
    bowler_replaced=st.booleans(),
)


@settings(max_examples=300, deadline=None)
@given(rules=rules_strategy, events=st.lists(garbage_event, max_size=40))
def test_lenient_replay_never_crashes_on_a_corrupt_log(rules, events):
    sim = Sim(rules, players=3)
    state = replay(sim.setup, events)
    assert state.events_seen == len(events)
    match_result(state)
