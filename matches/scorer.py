"""The scorer screen's logic, kept out of the views so it can be tested directly.

The screen is stateless: everything it needs comes from the match's ball log plus the
query string (choices made since the last ball, like the next batter or bowler). The
engine's `next_ball` says what is known; whatever is missing becomes the next step.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from django import forms

from accounts.models import PlayerProfile
from scoring import (
    BallEvent,
    End,
    EventKind,
    Extra,
    MatchState,
    PenaltyTo,
    ResultKind,
    Wicket,
    WicketType,
    next_ball,
)
from scoring import errors as E
from scoring.rules import RETIREMENTS, RUNS_MAY_COUNT, STRIKER_ONLY
from scoring.scorecard import overs_text, required_run_rate, run_rate
from scoring.state import DeliveryRecord
from teams.models import TeamMembership
from tournaments.models import Registration

from .engine_io import current_rules, match_state, result_for
from .models import Match

# --- Who is eligible for the XI -----------------------------------------------------------


def squad_pool(match: Match, team) -> list[PlayerProfile]:
    """Players the XI can be picked from: the approved registration squad in a
    tournament, otherwise the team's active members."""
    if match.tournament_id:
        reg = Registration.objects.filter(
            tournament_id=match.tournament_id,
            team=team,
            status=Registration.Status.APPROVED,
        ).first()
        return list(reg.squad.order_by("display_name")) if reg else []
    ids = TeamMembership.objects.filter(team=team, status=TeamMembership.Status.ACTIVE).values_list(
        "player_id", flat=True
    )
    return list(PlayerProfile.objects.filter(pk__in=ids).order_by("display_name"))


# --- The crease: who is facing, at the other end, and bowling -----------------------------


@dataclass
class Crease:
    striker: int | None = None
    non_striker: int | None = None
    bowler: int | None = None
    bowler_replaced: bool = False
    alone: bool = False


@dataclass
class Pick:
    """A choice the scorer must make before the next ball."""

    role: str  # "striker", "non_striker" or "bowler"
    title: str
    options: list[int]
    replacing: bool = False  # a mid-over bowler change (injury)


def _int(params, key: str) -> int | None:
    try:
        return int(params.get(key, ""))
    except (TypeError, ValueError):
        return None


def resolve_crease(state: MatchState, params) -> tuple[Crease, Pick | None]:
    """Combine what the engine knows with the scorer's choices since the last ball.
    Returns the crease and, if something is still missing, the next pick to ask for."""
    nb = next_ball(state)
    assert nb is not None
    inn = state.current
    crease = Crease(alone=nb.alone, bowler=nb.bowler)
    chosen_s, chosen_ns = _int(params, "striker"), _int(params, "non_striker")

    # A manual strike swap names the same two batters the other way round.
    if nb.striker and nb.non_striker and {chosen_s, chosen_ns} == {nb.striker, nb.non_striker}:
        crease.striker, crease.non_striker = chosen_s, chosen_ns
    else:
        crease.striker, crease.non_striker = nb.striker, nb.non_striker
        pool = list(nb.available_batters)
        if crease.striker is None and chosen_s in pool and chosen_s != crease.non_striker:
            crease.striker = chosen_s
        if (
            crease.non_striker is None
            and not nb.alone
            and chosen_ns in pool
            and chosen_ns != crease.striker
        ):
            crease.non_striker = chosen_ns

    taken = {crease.striker, crease.non_striker}
    free = [p for p in nb.available_batters if p not in taken]
    opening = not inn.batters
    if crease.striker is None:
        title = "Who's on strike?" if opening else "New batter on strike"
        return crease, Pick("striker", title, free)
    if crease.non_striker is None and not nb.alone:
        title = "Who's at the other end?" if opening else "New batter at the other end"
        return crease, Pick("non_striker", title, free)

    if _int(params, "change_bowler") and nb.bowler is not None:
        options = [p for p in inn.bowling_lineup if p != nb.bowler]
        return crease, Pick("bowler", "Who takes over this over?", options, replacing=True)
    replacement = _int(params, "bowler")
    if nb.bowler is not None and params.get("bowler_replaced") and replacement:
        crease.bowler, crease.bowler_replaced = replacement, True
        return crease, None
    crease.bowler = nb.bowler
    if crease.bowler is None:
        chosen = _int(params, "bowler")
        if chosen in nb.eligible_bowlers:
            crease.bowler = chosen
        else:
            over = inn.legal_balls // state.rules.balls_per_over + 1
            return crease, Pick("bowler", f"Who bowls over {over}?", list(nb.eligible_bowlers))
    return crease, None


# --- Turning a tap into a BallEvent -------------------------------------------------------


RUNS_PATTERN = re.compile(r"^([0-7])(b?)$")  # "4b" = a boundary four, "4" = four run


class BallForm(forms.Form):
    ball_id = forms.UUIDField()
    expected_seq = forms.IntegerField(min_value=0)
    #: Which submit button was pressed. Wicket, retirement and penalty fields count only
    #: when their own button sends them, so a half-filled sheet never leaks into a run tap.
    action = forms.ChoiceField(
        choices=[("", ""), ("wicket", "wicket"), ("retire", "retire"), ("penalty", "penalty")],
        required=False,
    )
    striker = forms.IntegerField(required=False)
    non_striker = forms.IntegerField(required=False)
    bowler = forms.IntegerField(required=False)
    bowler_replaced = forms.BooleanField(required=False)
    delivery = forms.ChoiceField(
        choices=[("legal", "legal"), ("wide", "wide"), ("no_ball", "no_ball")], required=False
    )
    runs_as = forms.ChoiceField(
        choices=[("bat", "bat"), ("bye", "bye"), ("leg_bye", "leg_bye")], required=False
    )
    runs = forms.CharField(required=False)
    wicket_type = forms.ChoiceField(
        choices=[("", "")] + [(w.value, w.value) for w in WicketType], required=False
    )
    wicket_runs = forms.IntegerField(required=False, min_value=0, max_value=7)
    out_end = forms.ChoiceField(
        choices=[("striker", "striker"), ("non_striker", "non_striker")], required=False
    )
    crease_end = forms.ChoiceField(
        choices=[("", ""), ("striker", "striker"), ("non_striker", "non_striker")], required=False
    )
    fielder = forms.IntegerField(required=False)
    second_fielder = forms.IntegerField(required=False)
    retire_who = forms.ChoiceField(
        choices=[("striker", "striker"), ("non_striker", "non_striker")], required=False
    )
    retire_type = forms.ChoiceField(
        choices=[(w.value, w.value) for w in RETIREMENTS], required=False
    )
    penalty_runs = forms.IntegerField(required=False, min_value=1, max_value=10)
    penalty_to = forms.ChoiceField(
        choices=[("batting", "batting"), ("fielding", "fielding")], required=False
    )
    confirm = forms.BooleanField(required=False)

    def clean_runs(self) -> tuple[int, bool]:
        raw = self.cleaned_data.get("runs") or "0"
        m = RUNS_PATTERN.match(raw)
        if not m:
            raise forms.ValidationError("Runs must be 0 to 7.")
        return int(m.group(1)), bool(m.group(2))

    def to_event(self) -> BallEvent:
        d = self.cleaned_data
        action = d.get("action") or ""
        if action == "penalty":
            return BallEvent(
                kind=EventKind.PENALTY,
                penalty_runs=d.get("penalty_runs") or 5,
                penalty_to=PenaltyTo(d.get("penalty_to") or "batting"),
            )
        striker, non_striker = d.get("striker"), d.get("non_striker")
        if action == "retire":
            player = striker if (d.get("retire_who") or "striker") == "striker" else non_striker
            return BallEvent(
                kind=EventKind.RETIREMENT,
                striker=striker,
                non_striker=non_striker,
                bowler=d.get("bowler"),
                wicket=Wicket(WicketType(d.get("retire_type") or WicketType.RETIRED_HURT), player),
            )
        out_end = d.get("out_end") or "striker"

        runs, boundary = d["runs"]
        wicket = None
        if action == "wicket" and d.get("wicket_type"):
            wtype = WicketType(d["wicket_type"])
            player = striker if wtype in STRIKER_ONLY or out_end == "striker" else non_striker
            fielders = tuple(f for f in (d.get("fielder"), d.get("second_fielder")) if f)
            end = None
            if wtype is WicketType.RUN_OUT:
                end = End(d.get("crease_end") or out_end)
            wicket = Wicket(wtype, player, fielders=fielders, end=end)
            runs, boundary = (
                (d.get("wicket_runs") or 0, False) if wtype in RUNS_MAY_COUNT else (0, False)
            )

        delivery = d.get("delivery") or "legal"
        runs_as = d.get("runs_as") or "bat"
        ev: dict[str, Any] = {
            "striker": striker,
            "non_striker": non_striker,
            "bowler": d.get("bowler"),
            "bowler_replaced": bool(d.get("bowler_replaced")),
            "wicket": wicket,
            "boundary": boundary,
        }
        if delivery == "wide":
            ev |= {"extra": Extra.WIDE, "extra_runs": runs}
        elif delivery == "no_ball":
            ev["extra"] = Extra.NO_BALL
            if runs_as == "bat":
                ev["runs"] = runs
            else:
                ev |= {"extra_runs": runs, "no_ball_extra": Extra(runs_as)}
        elif runs_as == "bat":
            ev["runs"] = runs
        else:
            ev |= {"extra": Extra(runs_as), "extra_runs": runs}
        return BallEvent(**ev)


# --- Scorer-friendly errors ---------------------------------------------------------------


FRIENDLY = {
    E.BOWLER_CONSECUTIVE: "{bowler} bowled the last over. Pick someone else.",
    E.BOWLER_QUOTA: "{bowler} has bowled all their overs. Pick someone else.",
    E.BOWLER_MID_OVER: "{bowler} can't take over mid-over unless the bowler is injured.",
    E.CREASE_MISMATCH: "The batters don't match who is at the crease. Refresh and pick again.",
    E.BATTER_NOT_AVAILABLE: "That batter can't bat now.",
    E.WICKET_NOT_ALLOWED: "That dismissal isn't possible off this delivery.",
    E.FIELDER_REQUIRED: "Pick the fielder for this dismissal.",
    E.MATCH_COMPLETE: "The match is over.",
}


def friendly_error(code: str, message: str, names: dict[int, str], event: BallEvent | None) -> str:
    template = FRIENDLY.get(code)
    if template is None or event is None:
        return message
    return template.format(bowler=names.get(event.bowler, "That bowler"))


# --- What the screen shows ----------------------------------------------------------------


@dataclass
class Cell:
    mark: str
    tone: str  # "dot", "run", "boundary", "wicket", "extra", "empty"
    newest: bool = False


def delivery_cell(d: DeliveryRecord) -> Cell:
    """One scorebook cell, toned by what happened on the delivery."""
    ev = d.event
    if ev.wicket is not None:
        tone = "wicket"
    elif ev.boundary:
        tone = "boundary"
    elif not d.legal or ev.extra is not Extra.NONE:
        tone = "extra"
    elif d.total_runs == 0:
        tone = "dot"
    else:
        tone = "run"
    return Cell("·" if d.mark == "0" else d.mark, tone)


@dataclass
class Screen:
    match: Match
    stage: str  # squads | toss | pick | pad | confirm | result
    names: dict[int, str]
    state: MatchState | None = None
    crease: Crease | None = None
    pick: Pick | None = None
    ball_id: uuid.UUID = field(default_factory=uuid.uuid4)
    expected_seq: int = 0
    message: str = ""
    error: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    # Values the templates read --------------------------------------------------------
    @property
    def offline(self) -> dict[str, Any] | None:
        """The snapshot the offline scorer starts from (M8), on the screens that score."""
        if self.stage not in ("pick", "pad", "confirm") or self.state is None:
            return None
        from .offline import scoring_snapshot

        return scoring_snapshot(self.match, self.state, self.names)

    @property
    def inn(self):
        return self.state.current if self.state else None

    def name(self, pid) -> str:
        return self.names.get(pid, "—")

    @property
    def team_names(self) -> dict[int, str]:
        m = self.match
        return {m.team_a_id: m.team_a.name, m.team_b_id: m.team_b.name}

    @property
    def score(self) -> dict[str, Any] | None:
        inn = self.inn
        if inn is None:
            return None
        rules = self.state.rules
        bpo = rules.balls_per_over
        out = {
            "team": self.team_names[inn.batting_team],
            "runs": inn.runs,
            "wickets": inn.wickets,
            "overs": overs_text(inn.legal_balls, bpo),
            "max_overs": overs_text(inn.max_legal_balls, bpo),
            "super_over": inn.is_super_over,
            "number": inn.number,
            "target": inn.target,
            "crr": run_rate(inn.runs, inn.legal_balls, bpo),
        }
        if inn.target is not None:
            out["need"] = inn.runs_needed
            out["balls_left"] = inn.balls_remaining
            out["rrr"] = required_run_rate(inn, bpo)
        return out

    @property
    def batters(self) -> list[dict[str, Any]]:
        inn, c = self.inn, self.crease
        if inn is None or c is None:
            return []
        rows = []
        for pid, on_strike in ((c.striker, True), (c.non_striker, False)):
            if pid is None:
                continue
            line = inn.batters.get(pid)
            rows.append(
                {
                    "name": self.name(pid),
                    "runs": line.runs if line else 0,
                    "balls": line.balls if line else 0,
                    "on_strike": on_strike,
                }
            )
        return rows

    @property
    def bowler(self) -> dict[str, Any] | None:
        inn, c = self.inn, self.crease
        if inn is None or c is None or c.bowler is None:
            return None
        line = inn.bowlers.get(c.bowler)
        bpo = self.state.rules.balls_per_over
        figures = "0-0-0-0"
        if line:
            figures = (
                f"{overs_text(line.legal_balls, bpo)}-{line.maidens}-{line.runs}-{line.wickets}"
            )
        return {"name": self.name(c.bowler), "figures": figures}

    @property
    def over_cells(self) -> list[Cell]:
        inn = self.inn
        if inn is None:
            return []
        bpo = self.state.rules.balls_per_over
        over_index = inn.legal_balls // bpo
        if inn.balls_this_over == 0 and inn.deliveries_this_over == 0 and inn.legal_balls:
            over_index -= 1  # show the over just finished until the next ball
        deliveries = [d for d in inn.deliveries if d.over == over_index]
        cells = [delivery_cell(d) for d in deliveries]
        if cells:
            cells[-1].newest = True
        legal = sum(1 for d in deliveries if d.legal)
        cells += [Cell("", "empty") for _ in range(max(bpo - legal, 0))]
        return cells

    @property
    def over_label(self) -> str:
        inn = self.inn
        bpo = self.state.rules.balls_per_over
        n = inn.legal_balls // bpo + 1
        if inn.balls_this_over == 0 and inn.deliveries_this_over == 0 and inn.legal_balls:
            return f"Over {n - 1} done"
        return f"Over {n}"

    @property
    def previous_innings(self) -> dict[str, Any] | None:
        """The innings just finished, for the innings-break card."""
        if self.state is None or len(self.state.innings) < 2:
            return None
        prev = self.state.innings[-2]
        return {
            "team": self.team_names[prev.batting_team],
            "score": f"{prev.runs}/{prev.wickets}",
            "overs": overs_text(prev.legal_balls, self.state.rules.balls_per_over),
        }

    @property
    def pick_options(self) -> list[tuple[int, str]]:
        return [(p, self.name(p)) for p in self.pick.options] if self.pick else []

    @property
    def fielders(self) -> list[tuple[int, str]]:
        inn = self.inn
        return [(p, self.name(p)) for p in inn.bowling_lineup] if inn else []

    @property
    def result(self) -> dict[str, Any] | None:
        if self.state is None:
            return None
        res = result_for(self.match, self.state)
        innings = [
            {
                "team": self.team_names[i.batting_team],
                "score": f"{i.runs}/{i.wickets}",
                "overs": overs_text(i.legal_balls, self.state.rules.balls_per_over),
                "super_over": i.is_super_over,
                "winner": i.batting_team == self.match.winner_id,
            }
            for i in self.state.innings
            if i.deliveries or i.complete
        ]
        return {
            "text": self.match.result_text or "Match over",
            "awaiting_bowl_out": res.kind is ResultKind.AWAITING_BOWL_OUT,
            "innings": innings,
        }


def player_names(match: Match) -> dict[int, str]:
    ids = match.squad.values_list("player_id", flat=True)
    return dict(PlayerProfile.objects.filter(pk__in=ids).values_list("pk", "display_name"))


def build_screen(match: Match, params=None, **extra: Any) -> Screen:
    """Work out which step the scorer is on and everything that step shows."""
    params = params or {}
    names = player_names(match)
    count = match.balls.count()
    screen = Screen(match=match, stage="pad", names=names, expected_seq=count, **extra)
    if match.status == Match.Status.SCHEDULED:
        for team in (match.team_a, match.team_b):
            if match.squad.filter(team=team, is_playing=True).count() < 2 or (
                _int(params, "edit_squad") == team.pk
            ):
                screen.stage = "squads"
                picked = set(
                    match.squad.filter(team=team, is_playing=True).values_list(
                        "player_id", flat=True
                    )
                )
                pool = squad_pool(match, team)
                size = current_rules(match).players_per_side
                if not picked:  # sensible default: the first players who can play
                    picked = {p.pk for p in [p for p in pool if p.user_id][:size]}
                screen.extra |= {"team": team, "pool": pool, "picked": picked, "max": size}
                return screen
        screen.stage = "toss"
        return screen

    state = match_state(match)
    screen.state = state
    closed = match.status == Match.Status.ABANDONED or match.result_type == Match.ResultType.AWARDED
    if state.finished or closed or match.status == Match.Status.COMPLETED:
        screen.stage = "result"
        screen.extra["closed"] = closed
        screen.crease = Crease()
        return screen
    screen.crease, screen.pick = resolve_crease(state, params)
    screen.stage = "pick" if screen.pick else "pad"
    screen.extra["innings_break"] = state.current.number > 1 and not state.current.deliveries
    return screen


def ends_innings(before: MatchState, after: MatchState) -> str:
    """'match', 'innings' or '' — whether applying a ball ends something."""
    if after.finished and not before.finished:
        return "match"
    if len(after.innings) > len(before.innings) or (
        after.current.complete and not before.current.complete
    ):
        return "innings"
    return ""
