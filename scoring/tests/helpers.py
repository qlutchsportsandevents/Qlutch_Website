"""A tiny scoring DSL for tests: fills in striker/non-striker/bowler like the scorer UI would."""

from __future__ import annotations

from typing import Any

import pytest

from scoring import (
    BallEvent,
    End,
    EventKind,
    Extra,
    MatchSetup,
    PenaltyTo,
    Rules,
    ScoringError,
    TeamSheet,
    Wicket,
    WicketType,
    apply,
    new_match,
    next_ball,
)


def lineup(prefix: str, n: int) -> tuple[str, ...]:
    return tuple(f"{prefix}{i}" for i in range(1, n + 1))


class Sim:
    def __init__(
        self,
        rules: Rules | None = None,
        *,
        players: int = 7,
        b_players: int | None = None,
        batting_first: str = "A",
    ) -> None:
        self.setup = MatchSetup(
            rules or Rules(),
            TeamSheet("A", lineup("a", players)),
            TeamSheet("B", lineup("b", b_players or players)),
            batting_first,
        )
        self.state = new_match(self.setup)
        self.events: list[BallEvent] = []

    # --- views ---------------------------------------------------------------------
    @property
    def inn(self):
        return self.state.current

    def innings(self, n: int):
        return self.state.innings[n - 1]

    def batter(self, p: str):
        return self.inn.batters[p]

    def bowler(self, p: str):
        return self.inn.bowlers[p]

    # --- building events -----------------------------------------------------------
    def _fill(self, kw: dict[str, Any]) -> BallEvent:
        nb = next_ball(self.state)
        assert nb is not None, "match is finished"
        requested = kw.pop("new", ())
        new = [requested] if isinstance(requested, str) else list(requested)
        pool = [p for p in nb.available_batters if p not in new]

        def incoming() -> str:
            if new:
                return new.pop(0)
            return pool.pop(0)

        striker = kw.pop("striker", None) or nb.striker or incoming()
        if "non_striker" in kw:
            non_striker = kw.pop("non_striker")
        elif nb.alone:
            non_striker = None
        else:
            non_striker = nb.non_striker
            if non_striker is None:
                if striker in pool:
                    pool.remove(striker)
                non_striker = incoming()
        bowler = kw.pop("bowler", None) or nb.bowler or self._pick_bowler(nb.eligible_bowlers)
        return BallEvent(striker=striker, non_striker=non_striker, bowler=bowler, **kw)

    def _pick_bowler(self, eligible: tuple) -> str:
        assert eligible, "no eligible bowler"
        balls = {
            b: (self.inn.bowlers[b].legal_balls if b in self.inn.bowlers else 0) for b in eligible
        }
        return min(eligible, key=lambda b: (balls[b], self.inn.bowling_lineup.index(b)))

    def push(self, ev: BallEvent) -> BallEvent:
        self.state = apply(self.state, ev)
        self.events.append(ev)
        return ev

    def ball(self, runs: int = 0, **kw: Any) -> BallEvent:
        return self.push(self._fill({**kw, "runs": runs}))

    def four(self, **kw: Any) -> BallEvent:
        return self.ball(4, boundary=True, **kw)

    def six(self, **kw: Any) -> BallEvent:
        return self.ball(6, boundary=True, **kw)

    def dots(self, n: int, **kw: Any) -> None:
        for _ in range(n):
            self.ball(0, **kw)

    def balls(self, *runs: int) -> None:
        for r in runs:
            self.ball(r)

    def wide(self, extra_runs: int = 0, **kw: Any) -> BallEvent:
        return self.ball(extra=Extra.WIDE, extra_runs=extra_runs, **kw)

    def no_ball(self, runs: int = 0, **kw: Any) -> BallEvent:
        return self.ball(runs, extra=Extra.NO_BALL, **kw)

    def bye(self, n: int, **kw: Any) -> BallEvent:
        return self.ball(extra=Extra.BYE, extra_runs=n, **kw)

    def leg_bye(self, n: int, **kw: Any) -> BallEvent:
        return self.ball(extra=Extra.LEG_BYE, extra_runs=n, **kw)

    def out(
        self,
        kind: WicketType = WicketType.BOWLED,
        *,
        player: str | None = None,
        fielders: tuple[str, ...] | None = None,
        end: End | None = None,
        **kw: Any,
    ) -> BallEvent:
        ev = self._fill(kw)
        if fielders is None:
            needs = kind in (WicketType.CAUGHT, WicketType.STUMPED)
            fielders = (self.inn.bowling_lineup[-1],) if needs else ()
        wicket = Wicket(kind, player or ev.striker, fielders, end)
        return self.push(_replace(ev, wicket=wicket))

    def run_out(self, runs: int = 0, *, player: str | None = None, **kw: Any) -> BallEvent:
        return self.out(WicketType.RUN_OUT, player=player, runs=runs, **kw)

    def retire(self, kind: WicketType, player: str | None = None) -> BallEvent:
        p = player or self.inn.striker
        return self.push(BallEvent(kind=EventKind.RETIREMENT, wicket=Wicket(kind, p)))

    def timed_out(self, player: str | None = None) -> BallEvent:
        nb = next_ball(self.state)
        p = player or nb.available_batters[0]
        return self.push(
            BallEvent(kind=EventKind.TIMED_OUT, wicket=Wicket(WicketType.TIMED_OUT, p))
        )

    def penalty(self, runs: int = 5, to: PenaltyTo = PenaltyTo.BATTING) -> BallEvent:
        return self.push(BallEvent(kind=EventKind.PENALTY, penalty_runs=runs, penalty_to=to))

    def overs(self, n: int, runs: int = 0) -> None:
        for _ in range(n * self.setup.rules.balls_per_over):
            self.ball(runs)

    def rejects(self, code: str, ev: BallEvent | None = None, **kw: Any) -> ScoringError:
        """Assert the next ball is refused with `code`; state must not change."""
        before = self.state
        event = ev if ev is not None else self._fill(kw)
        with pytest.raises(ScoringError) as info:
            apply(self.state, event)
        assert info.value.code == code, info.value.message
        assert self.state is before
        return info.value

    def fill(self, **kw: Any) -> BallEvent:
        return self._fill(kw)


def _replace(ev: BallEvent, **changes: Any) -> BallEvent:
    from dataclasses import replace

    return replace(ev, **changes)
