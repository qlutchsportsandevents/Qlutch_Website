"""Event sourcing guarantees: replay, undo, edits, lenient mode, immutability."""

from dataclasses import replace

import pytest

from scoring import (
    BallEvent,
    End,
    EventKind,
    Extra,
    Mode,
    Rules,
    ScoringError,
    Wicket,
    WicketType,
    apply,
    replay,
    validate,
)
from scoring import errors as E

from .helpers import Sim


def a_busy_innings() -> Sim:
    s = Sim()
    s.balls(1, 0, 4)
    s.wide(1)
    s.no_ball(2)
    s.ball(0)
    s.out()
    s.balls(2, 6)
    s.bye(1)
    s.run_out(1, player="a2", end=End.NON_STRIKER)
    s.ball(3)
    return s


def test_replay_reproduces_the_state():
    s = a_busy_innings()
    assert replay(s.setup, s.events, mode=Mode.STRICT) == s.state
    assert replay(s.setup, s.events) == s.state


def test_apply_does_not_modify_its_input():
    s = Sim()
    before = s.state
    snapshot = replay(s.setup, [])
    after = apply(before, s.fill(runs=4))
    assert before == snapshot
    assert after.current.runs == 4


def test_undo_is_replay_without_the_last_event():
    s = a_busy_innings()
    states = [replay(s.setup, s.events[:i]) for i in range(len(s.events) + 1)]
    sim = Sim()
    for i, ev in enumerate(s.events):
        assert sim.state == states[i]
        sim.push(ev)


def test_editing_a_past_ball_recomputes_everything_after_it():
    s = Sim()
    s.balls(1, 1, 1)
    edited = [replace(s.events[0], runs=3), *s.events[1:]]
    state = replay(s.setup, edited)
    assert state.current.runs == 5
    assert state.current.batters["a1"].runs == 4


def test_strict_replay_raises_on_an_illegal_log():
    s = Sim()
    bad = BallEvent(striker="a1", non_striker="a2", bowler="b1", runs=9)
    with pytest.raises(ScoringError) as info:
        replay(s.setup, [bad], mode=Mode.STRICT)
    assert info.value.code == E.INVALID_RUNS


def test_lenient_replay_records_violations_and_applies_the_event():
    """A rule tightened later must not stop an old scorecard from rendering."""
    s = Sim()
    s.ball(0)
    stored = [*s.events, BallEvent(striker="a1", non_striker="a2", bowler="b2")]  # mid-over
    state = replay(s.setup, stored)
    assert state.current.legal_balls == 2
    assert state.current.bowlers["b2"].legal_balls == 1
    (violation,) = state.violations
    assert violation.seq == 1
    assert not violation.skipped
    assert violation.issues[0].code == E.BOWLER_MID_OVER


def test_lenient_replay_skips_impossible_events():
    s = Sim()
    stored = [BallEvent(striker="a1", non_striker="a2"), BallEvent(kind=EventKind.PENALTY)]
    state = replay(s.setup, stored)
    assert [v.skipped for v in state.violations] == [True, True]
    assert state.events_seen == 2
    assert state.current.runs == 0


def test_lenient_replay_tolerates_a_dismissed_batter_reappearing():
    s = Sim()
    s.out()
    stored = [*s.events, BallEvent(striker="a1", non_striker="a2", bowler="b1", runs=1)]
    state = replay(s.setup, stored)
    assert state.current.batters["a1"].runs == 1
    assert state.violations[0].issues[0].code == E.BATTER_NOT_AVAILABLE


def test_lenient_replay_dismissal_of_someone_not_at_the_crease():
    s = Sim()
    ev = BallEvent(
        striker="a1",
        non_striker="a2",
        bowler="b1",
        wicket=Wicket(WicketType.RUN_OUT, "a5"),
    )
    state = replay(s.setup, [ev])
    assert state.current.batters["a5"].status == "out"
    assert state.current.striker == "a1"


def test_validate_lists_every_problem():
    s = Sim()
    ev = BallEvent(striker="a1", non_striker="a1", bowler="a3", runs=9, extra_runs=1)
    codes = {i.code for i in validate(s.state, ev)}
    assert {E.SAME_BATTER, E.NOT_IN_BOWLING_XI, E.INVALID_RUNS, E.INVALID_EXTRA} <= codes


def test_scoring_error_carries_code_and_message():
    s = Sim()
    err = s.rejects(E.INVALID_RUNS, runs=8)
    assert "between 0 and 7" in str(err)
    assert err.message == str(err)


def test_rules_snapshot_round_trip_changes_nothing():
    rules = Rules(retire_at_runs=25, wide_runs=0, wide_rebowl=False)
    s = Sim(rules)
    s.balls(1, 2)
    s.wide()
    again = Sim(Rules.from_dict(rules.to_dict()))
    for ev in s.events:
        again.push(ev)
    assert again.state.current == s.state.current


def test_no_ball_free_hit_sequence_replays_identically():
    s = Sim()
    s.no_ball(6, boundary=True)
    s.wide()
    s.run_out(1, player="a1", end=End.STRIKER)
    s.ball(0, extra=Extra.NONE)
    assert replay(s.setup, s.events) == s.state
