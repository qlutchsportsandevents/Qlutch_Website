"""Rebuild vectors.json: cricket matches the Python and TypeScript engines must agree on.

    .venv/bin/python -m scoring.tests.make_vectors

Each is a match under random rules with some impossible balls mixed in. The phone's engine
(`mobile/src/engine/cricket.ts`) must refuse the same balls for the same reason and end up
with the same innings, down to every batter's fours.
"""

from __future__ import annotations

import json
import random
import sys
from dataclasses import fields
from pathlib import Path
from typing import Any

from scoring import (
    BallEvent,
    BallType,
    End,
    EventKind,
    Extra,
    MatchSetup,
    MatchState,
    PenaltyTo,
    Rules,
    ScoringError,
    TeamSheet,
    TieHandling,
    Wicket,
    WicketType,
    apply,
    match_result,
    new_match,
    next_ball,
    result_text,
)
from scoring.scorecard import dismissal_text
from scoring.state import InningsState

FILE = Path(__file__).with_name("vectors.json")
W = WicketType
#: Whatever equals this is left out of an event's JSON.
DEFAULT = BallEvent()


def _rules(rng: random.Random) -> Rules:
    return Rules(
        overs_per_innings=rng.randint(1, 3),
        balls_per_over=rng.choice([6, 6, 6, 4]),
        max_overs_per_bowler=rng.choice([None, 1, 2]),
        allow_consecutive_overs=rng.random() < 0.3,
        wide_runs=rng.randint(0, 2),
        wide_rebowl=rng.random() < 0.7,
        no_ball_runs=rng.randint(0, 2),
        no_ball_rebowl=rng.random() < 0.7,
        free_hit=rng.random() < 0.6,
        last_batter_bats_alone=rng.random() < 0.5,
        retire_at_runs=rng.choice([None, None, 6, 12]),
        retired_may_return=rng.random() < 0.5,
        tie_handling=rng.choice(list(TieHandling)),
        super_over_wickets=rng.choice([1, 2]),
        ball_type=rng.choice(list(BallType)),
    )


def _event(rng: random.Random, state: MatchState) -> BallEvent:
    """A likely next event, picking batters and bowlers the way a scorer does."""
    nb = next_ball(state)
    assert nb is not None
    roll = rng.random()
    pool = list(nb.available_batters)
    rng.shuffle(pool)
    at_crease = [p for p in (nb.striker, nb.non_striker) if p is not None]
    if roll < 0.02:
        to = rng.choice(list(PenaltyTo))
        return BallEvent(kind=EventKind.PENALTY, penalty_runs=5, penalty_to=to)
    if roll < 0.06 and at_crease:
        kind = rng.choice([W.RETIRED_HURT, W.RETIRED_NOT_OUT, W.RETIRED_OUT])
        return BallEvent(kind=EventKind.RETIREMENT, wicket=Wicket(kind, rng.choice(at_crease)))
    if roll < 0.08 and nb.vacancies and pool:
        return BallEvent(kind=EventKind.TIMED_OUT, wicket=Wicket(W.TIMED_OUT, pool[0]))

    striker = nb.striker or (pool.pop() if pool else None)
    pool = [p for p in pool if p != striker]
    non_striker = nb.non_striker
    if non_striker is None and not nb.alone:
        non_striker = pool.pop() if pool else None
    if non_striker is not None and rng.random() < 0.03:
        striker, non_striker = non_striker, striker
    who: dict[str, Any] = {
        "striker": striker,
        "non_striker": non_striker,
        "bowler": nb.bowler or rng.choice(nb.eligible_bowlers),
    }
    fielding = state.current.bowling_lineup
    if nb.bowler is not None and rng.random() < 0.03:
        who |= {
            "bowler": rng.choice([p for p in fielding if p != nb.bowler]),
            "bowler_replaced": True,
        }
    roll = rng.random()
    if roll < 0.55:
        runs = rng.choice([0, 0, 0, 1, 1, 2, 3, 4, 4, 6])
        return BallEvent(**who, runs=runs, boundary=runs in (4, 6) and rng.random() < 0.8)
    if roll < 0.65:
        more = rng.choice([0, 0, 0, 1, 2, 4])
        return BallEvent(
            **who, extra=Extra.WIDE, extra_runs=more, boundary=more == 4 and rng.random() < 0.5
        )
    if roll < 0.75:
        if rng.random() < 0.3:
            return BallEvent(
                **who,
                extra=Extra.NO_BALL,
                extra_runs=rng.randint(1, 4),
                no_ball_extra=rng.choice([Extra.BYE, Extra.LEG_BYE]),
            )
        return BallEvent(**who, extra=Extra.NO_BALL, runs=rng.choice([0, 1, 2, 4, 6]))
    if roll < 0.82:
        extra = rng.choice([Extra.BYE, Extra.LEG_BYE])
        return BallEvent(**who, extra=extra, extra_runs=rng.randint(1, 4))
    kind = rng.choice([W.BOWLED, W.CAUGHT, W.LBW, W.STUMPED, W.HIT_WICKET, W.RUN_OUT, W.RUN_OUT])
    fielders = tuple(rng.sample(fielding, rng.choice([1, 1, 2]) if kind is W.RUN_OUT else 1))
    if kind is W.CAUGHT and rng.random() < 0.2:
        fielders = (who["bowler"],)
    if kind is W.RUN_OUT:
        out = rng.choice([p for p in (striker, non_striker) if p is not None] or [striker])
        end = rng.choice([None, End.STRIKER, End.NON_STRIKER])
        return BallEvent(**who, runs=rng.randint(0, 3), wicket=Wicket(kind, out, fielders, end))
    extra = rng.choice([Extra.NONE, Extra.NONE, Extra.NONE, Extra.WIDE, Extra.NO_BALL])
    return BallEvent(**who, extra=extra, wicket=Wicket(kind, striker, fielders))


def _nonsense(rng: random.Random) -> BallEvent:
    who = ["a1", "a2", "a3", "b1", "b2", "b3", "b9", None]
    wicket = None
    if rng.random() < 0.6:
        fielders = tuple(p for p in rng.sample(who, rng.randint(0, 2)) if p)
        wicket = Wicket(rng.choice(list(W)), rng.choice(who[:7]), fielders)
    return BallEvent(
        kind=rng.choice([EventKind.DELIVERY] * 5 + list(EventKind)),
        striker=rng.choice(who),
        non_striker=rng.choice(who),
        bowler=rng.choice(who),
        runs=rng.randint(-1, 9),
        boundary=rng.random() < 0.3,
        extra=rng.choice(list(Extra)),
        extra_runs=rng.choice([0, 0, 0, 1, 4, 9]),
        no_ball_extra=rng.choice([Extra.BYE, Extra.LEG_BYE]),
        wicket=wicket,
        penalty_runs=rng.choice([0, 0, 0, 5]),
    )


def _spoilt(rng: random.Random, event: BallEvent) -> BallEvent:
    """A likely event with one thing wrong, so the later checks are reached too."""
    other = _nonsense(rng)
    name = rng.choice([f.name for f in fields(BallEvent) if f.name not in ("id", "kind")])
    values = {f.name: getattr(event, f.name) for f in fields(BallEvent)}
    return BallEvent(**values | {name: getattr(other, name)})


def event_json(ev: BallEvent) -> dict[str, Any]:
    """Only what differs from a plain dot ball."""
    out: dict[str, Any] = {}
    for f in fields(BallEvent):
        value = getattr(ev, f.name)
        if f.name == "id" or value == getattr(DEFAULT, f.name):
            continue
        out[f.name] = value
    if ev.wicket is not None:
        out["wicket"] = _wicket(ev.wicket)
    return out


def _wicket(w: Wicket | None) -> dict[str, Any] | None:
    if w is None:
        return None
    return {
        "kind": w.kind,
        "player_out": w.player_out,
        "fielders": list(w.fielders),
        "end": w.end,
    }


def _tone(d) -> str:
    """The colour of the ball in the over strip, as in matches.scorer.delivery_cell."""
    if d.event.wicket is not None:
        return "wicket"
    if d.event.boundary:
        return "boundary"
    if not d.legal or d.event.extra is not Extra.NONE:
        return "extra"
    return "run" if d.total_runs else "dot"


def innings_json(inn: InningsState) -> dict[str, Any]:
    """In the shape of `Innings` in cricket.ts."""
    return {
        "number": inn.number,
        "batting": inn.batting_team,
        "super_over": inn.is_super_over,
        "max_legal_balls": inn.max_legal_balls,
        "max_wickets": inn.max_wickets,
        "target": inn.target,
        "runs": inn.runs,
        "wickets": inn.wickets,
        "legal_balls": inn.legal_balls,
        "extras": {
            "wides": inn.extras.wides,
            "no_balls": inn.extras.no_balls,
            "byes": inn.extras.byes,
            "leg_byes": inn.extras.leg_byes,
            "penalties": inn.extras.penalties,
        },
        "batters": [
            {
                "player": b.player,
                "runs": b.runs,
                "balls": b.balls,
                "fours": b.fours,
                "sixes": b.sixes,
                "status": b.status,
                "wicket": _wicket(b.wicket),
                "bowler": b.bowler,
                "retired_by_rule": b.retired_by_rule,
                "returned": b.returned,
            }
            for b in inn.batters.values()
        ],
        "bowlers": [
            {
                "player": b.player,
                "legal_balls": b.legal_balls,
                "runs": b.runs,
                "wickets": b.wickets,
                "dots": b.dots,
                "wides": b.wides,
                "no_balls": b.no_balls,
                "maidens": b.maidens,
            }
            for b in inn.bowlers.values()
        ],
        "striker": inn.striker,
        "non_striker": inn.non_striker,
        "alone": inn.alone,
        "current_bowler": inn.current_bowler,
        "over_bowlers": inn.over_bowlers,
        "barred_bowlers": sorted(inn.barred_bowlers),
        "overs": len(inn.overs),
        "balls_this_over": inn.balls_this_over,
        "deliveries_this_over": inn.deliveries_this_over,
        "free_hit": inn.free_hit,
        "complete": inn.complete,
        "end_reason": inn.end_reason,
        "fall_of_wickets": [
            {
                "number": f.number,
                "runs": f.runs,
                "player": f.player,
                "legal_balls": f.legal_balls,
            }
            for f in inn.fall_of_wickets
        ],
        "deliveries": [
            {
                "over": d.over,
                "ball": d.ball,
                "legal": d.legal,
                "mark": d.mark,
                "tone": _tone(d),
                "score": d.score,
                "wickets": d.wickets,
                "striker": d.event.striker,
                "bowler": d.event.bowler,
            }
            for d in inn.deliveries
        ],
    }


def play(rng: random.Random) -> dict[str, Any]:
    rules = _rules(rng)
    size = {"a": rng.randint(2, 6), "b": rng.randint(2, 6)}
    first = rng.choice("ab")
    setup = MatchSetup(
        rules=rules,
        team_a=TeamSheet("a", tuple(f"a{i + 1}" for i in range(size["a"]))),
        team_b=TeamSheet("b", tuple(f"b{i + 1}" for i in range(size["b"]))),
        batting_first=first,
    )
    state = new_match(setup)
    tries: list[list] = []
    for _ in range(rng.choice([15, 300, 300, 300])):
        if state.finished:
            tries.append([event_json(_nonsense(rng)), "match_complete"])
            break
        event = _event(rng, state)
        roll = rng.random()
        if roll < 0.04:
            event = _nonsense(rng)
        elif roll < 0.12:
            event = _spoilt(rng, event)
        try:
            state = apply(state, event)
            tries.append([event_json(event), None])
        except ScoringError as exc:
            tries.append([event_json(event), exc.code])
    names = {"a": "Kings", "b": "Queens"}
    result = match_result(state)
    nb = next_ball(state)
    return {
        "rules": rules.to_dict(),
        "size": size,
        "batting_first": first,
        "tries": tries,
        "innings": [innings_json(i) for i in state.innings],
        "finished": state.finished,
        "available": list(nb.available_batters) if nb else None,
        "eligible": list(nb.eligible_bowlers) if nb and nb.new_over else None,
        "result": {
            "kind": result.kind,
            "winner": result.winner,
            "text": "" if result.kind == "in_progress" else result_text(result, names.__getitem__),
        },
        "dismissals": [[dismissal_text(b, str) for b in i.batters.values()] for i in state.innings],
    }


def build(count: int = 80, seed: int = 11) -> dict[str, Any]:
    rng = random.Random(seed)
    return {"default_rules": Rules().to_dict(), "matches": [play(rng) for _ in range(count)]}


if __name__ == "__main__":
    # `make_vectors 5000 7 /tmp/big.json` makes a bigger set for a deeper one-off check.
    count, seed, path = (*sys.argv[1:], *("80", "11", str(FILE))[len(sys.argv) - 1 :])
    target = Path(path)
    target.write_text(json.dumps(build(int(count), int(seed)), separators=(",", ":")) + "\n")
    print(f"{target}: {target.stat().st_size // 1024} KB")
