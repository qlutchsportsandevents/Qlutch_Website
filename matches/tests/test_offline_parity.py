"""M8: the offline scorer's JavaScript engine must agree with the Python engine.

Random innings under random rules are played in Python. At a random point the innings is
snapshotted (the snapshot the browser stores), then the following deliveries are applied
both in Python and, in one Node run, by `static/js/scoring-engine.js`. After every
delivery the two innings must match field for field.
"""

from __future__ import annotations

import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest
from django.conf import settings

from matches.offline import event_from_json, innings_dict
from scoring import (
    BallEvent,
    End,
    EventKind,
    Extra,
    MatchSetup,
    Rules,
    ScoringError,
    TeamSheet,
    TieHandling,
    Wicket,
    WicketType,
    apply,
    new_match,
    next_ball,
)

W = WicketType
ENGINE = Path(settings.BASE_DIR) / "static" / "js" / "scoring-engine.js"
CASES = 1000

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")


def random_rules(rng: random.Random) -> Rules:
    return Rules(
        overs_per_innings=rng.randint(1, 3),
        players_per_side=7,
        max_overs_per_bowler=rng.choice([None, 1, 2]),
        allow_consecutive_overs=rng.random() < 0.5,
        wide_runs=rng.randint(0, 2),
        wide_rebowl=rng.random() < 0.5,
        no_ball_runs=rng.randint(0, 2),
        no_ball_rebowl=rng.random() < 0.5,
        free_hit=rng.random() < 0.5,
        last_batter_bats_alone=rng.random() < 0.5,
        retire_at_runs=rng.choice([None, 6, 12]),
        retired_may_return=rng.random() < 0.5,
        tie_handling=rng.choice(list(TieHandling)),
    )


def random_event(rng: random.Random, state, *, deliveries_only: bool) -> BallEvent | None:
    """A plausible next event, picking batters and bowlers the way the scorer screen does."""
    nb = next_ball(state)
    if nb is None:
        return None
    inn = state.current
    if not deliveries_only and rng.random() < 0.05:
        p = nb.striker or nb.non_striker
        if p is not None:
            kind = rng.choice([W.RETIRED_HURT, W.RETIRED_NOT_OUT, W.RETIRED_OUT])
            return BallEvent(kind=EventKind.RETIREMENT, wicket=Wicket(kind, p))
    pool = list(nb.available_batters)
    rng.shuffle(pool)
    striker = nb.striker if nb.striker is not None else (pool.pop() if pool else None)
    non_striker = nb.non_striker
    if non_striker is None and not nb.alone:
        pool = [p for p in pool if p != striker]
        non_striker = pool.pop() if pool else None
    bowler = nb.bowler or rng.choice(nb.eligible_bowlers)
    base = {"striker": striker, "non_striker": non_striker, "bowler": bowler}
    fielder = inn.bowling_lineup[-1]
    roll = rng.random()
    if roll < 0.45:
        runs = rng.choice([0, 0, 1, 1, 2, 3, 4, 6])
        return BallEvent(**base, runs=runs, boundary=runs in (4, 6) and rng.random() < 0.8)
    if roll < 0.55:
        return BallEvent(**base, extra=Extra.WIDE, extra_runs=rng.choice([0, 0, 1, 4]))
    if roll < 0.65:
        if rng.random() < 0.6:
            runs = rng.choice([0, 1, 2, 4, 6])
            return BallEvent(**base, extra=Extra.NO_BALL, runs=runs, boundary=runs in (4, 6))
        return BallEvent(
            **base,
            extra=Extra.NO_BALL,
            extra_runs=rng.randint(1, 3),
            no_ball_extra=rng.choice([Extra.BYE, Extra.LEG_BYE]),
        )
    if roll < 0.72:
        return BallEvent(
            **base, extra=rng.choice([Extra.BYE, Extra.LEG_BYE]), extra_runs=rng.randint(1, 4)
        )
    if roll < 0.88:
        kind = rng.choice([W.BOWLED, W.CAUGHT, W.LBW, W.STUMPED, W.HIT_WICKET])
        extra = rng.choice([Extra.NONE, Extra.NONE, Extra.WIDE])
        fielders = (fielder,) if kind in (W.CAUGHT, W.STUMPED) else ()
        return BallEvent(**base, extra=extra, wicket=Wicket(kind, striker, fielders))
    out = striker if non_striker is None or rng.random() < 0.5 else non_striker
    end = rng.choice([None, End.STRIKER, End.NON_STRIKER])
    extra = rng.choice([Extra.NONE, Extra.NONE, Extra.NO_BALL])
    return BallEvent(
        **base, runs=rng.randint(0, 3), extra=extra, wicket=Wicket(W.RUN_OUT, out, (fielder,), end)
    )


def event_json(ev: BallEvent) -> dict:
    w = ev.wicket
    return {
        "kind": "delivery",
        "striker": ev.striker,
        "non_striker": ev.non_striker,
        "bowler": ev.bowler,
        "runs": ev.runs,
        "boundary": ev.boundary,
        "extra": ev.extra.value,
        "extra_runs": ev.extra_runs,
        "no_ball_extra": ev.no_ball_extra.value,
        "wicket": None
        if w is None
        else {
            "kind": w.kind.value,
            "player_out": w.player_out,
            "fielders": list(w.fielders),
            "end": w.end.value if w.end else None,
        },
    }


def build_case(seed: int) -> dict | None:
    rng = random.Random(seed)
    rules = random_rules(rng)
    n = rng.randint(2, 5)
    setup = MatchSetup(
        rules,
        TeamSheet(1, tuple(range(101, 101 + n))),
        TeamSheet(2, tuple(range(201, 201 + n))),
        1,
    )
    state = new_match(setup)
    # Play a while (anything goes), then snapshot the innings in progress.
    for _ in range(rng.randint(0, 20)):
        ev = random_event(rng, state, deliveries_only=False)
        if ev is None:
            break
        try:
            state = apply(state, ev)
        except ScoringError:
            continue
    if state.finished:
        return None
    number = state.current.number
    start = innings_dict(state.current, rules)
    steps = []
    for _ in range(60):
        if state.finished or state.current.number != number:
            break
        ev = random_event(rng, state, deliveries_only=True)
        if ev is None:
            break
        try:
            state = apply(state, ev)
        except ScoringError:
            continue
        data = event_json(ev)
        assert event_from_json(json.loads(json.dumps(data))) == ev  # the wire format round-trips
        steps.append({"event": data, "expect": innings_dict(state.innings[number - 1], rules)})
    return {"seed": seed, "start": start, "steps": steps} if steps else None


RUNNER = """
const engine = require(process.argv[1]);
const cases = JSON.parse(require("fs").readFileSync(0, "utf8"));
const out = cases.map((c) => {
  let inn = c.start;
  return c.steps.map((s) => (inn = engine.deliver(inn, s.event)));
});
process.stdout.write(JSON.stringify(out));
"""


def test_js_engine_matches_python():
    cases = [c for seed in range(CASES) if (c := build_case(seed))]
    assert len(cases) > CASES // 3
    deliveries = sum(len(c["steps"]) for c in cases)
    assert deliveries > 3000
    done = subprocess.run(
        ["node", "-e", RUNNER, str(ENGINE)],
        input=json.dumps(cases),
        capture_output=True,
        text=True,
        check=True,
    )
    results = json.loads(done.stdout)
    for case, got in zip(cases, results, strict=True):
        for i, (step, js) in enumerate(zip(case["steps"], got, strict=True)):
            assert js == step["expect"], f"seed {case['seed']}, delivery {i + 1}: {step['event']}"


def test_engine_helpers_in_node():
    """The pad helpers: building a delivery from taps, and the reasons a tap is refused."""
    script = """
const e = require(process.argv[1]);
const crease = { striker: 1, non_striker: 2, bowler: 9, alone: false };
const inn = { free_hit: true };
const out = {
  four: e.eventFromTap(crease, { runs: 4, boundary: true }),
  nbBye: e.eventFromTap(crease, { runs: 2, delivery: "no_ball", runs_as: "bye" }),
  legBye: e.eventFromTap(crease, { runs: 1, runs_as: "leg_bye" }),
  wide: e.eventFromTap(crease, { runs: 1, delivery: "wide" }),
  caught: e.eventFromTap(crease, { runs: 3, wicket: { kind: "caught", fielder: 7 } }),
  runOut: e.eventFromTap(crease, { wicket: { kind: "run_out", out_end: "non_striker", runs: 1 } }),
  freeHit: e.problem(inn, e.eventFromTap(crease, { wicket: { kind: "bowled" } })),
  noCatcher: e.problem({}, e.eventFromTap(crease, { wicket: { kind: "caught" } })),
  offWide: e.problem({}, e.eventFromTap(crease, { delivery: "wide", wicket: { kind: "lbw" } })),
};
process.stdout.write(JSON.stringify(out));
"""
    done = subprocess.run(
        ["node", "-e", script, str(ENGINE)], capture_output=True, text=True, check=True
    )
    out = json.loads(done.stdout)
    assert out["four"]["runs"] == 4
    assert out["four"]["boundary"] is True
    assert (out["nbBye"]["extra"], out["nbBye"]["extra_runs"], out["nbBye"]["runs"]) == (
        "no_ball",
        2,
        0,
    )
    assert (out["legBye"]["extra"], out["legBye"]["extra_runs"]) == ("leg_bye", 1)
    assert (out["wide"]["extra"], out["wide"]["extra_runs"]) == ("wide", 1)
    assert out["caught"]["runs"] == 0  # no runs when caught
    assert out["caught"]["wicket"] == {
        "kind": "caught",
        "player_out": 1,
        "fielders": [7],
        "end": None,
    }
    assert out["runOut"]["wicket"]["player_out"] == 2
    assert out["runOut"]["wicket"]["end"] == "non_striker"
    assert out["runOut"]["runs"] == 1
    assert "Free hit" in out["freeHit"]
    assert out["noCatcher"] == "Choose who took the catch."
    assert "off a wide" in out["offWide"]
    for key in ("four", "nbBye", "legBye", "wide", "caught", "runOut"):
        event_from_json(out[key])  # the server accepts what the pad builds
