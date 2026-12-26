"""What anyone can see about a match: the live summary, the scorecard, over by over.

Everything is read from the engine's replay of the ball log, the same state the scorer
screen uses, so the public pages can never disagree with it. Replaying a box-cricket match
takes a few milliseconds, and polling rarely needs it: every page's ETag is the match's
`version` (plus the release, so a deploy that changes the markup is never answered with a
stale 304), so an unchanged match answers 304 before anything is replayed.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db.models import Q, QuerySet
from django.utils import timezone

from core.templatetags.qlutch import team_code
from scoring import MatchState
from scoring.scorecard import dismissal_text, economy, overs_text, strike_rate
from scoring.state import BatterStatus, InningsState

from .engine_io import match_state
from .models import Match
from .scorer import Cell, Crease, Screen, delivery_cell, player_names
from .sport_public import sport_screen

FINAL = (Match.Status.COMPLETED, Match.Status.ABANDONED)


def visible_matches() -> QuerySet[Match]:
    """Matches anyone may see: both teams known, and a friendly or a public tournament.
    Not quick matches: those open only with the code in their link (`shared_match`)."""
    return (
        Match.objects.select_related("team_a", "team_b", "tournament__organiser", "toss_winner")
        .exclude(Q(team_a=None) | Q(team_b=None))
        .filter(Q(tournament=None) | Q(tournament__is_public=True))
        .filter(share_code=None, hidden=False)
        .exclude(tournament__organiser__is_active=False)
    )


def official_matches() -> QuerySet[Match]:
    """The visible matches that are Qlutch's own: what its landing and Live pages show."""
    return visible_matches().filter(tournament__organiser=None)


@cache
def release() -> str:
    """A short fingerprint of the markup and styles the public pages are built from.

    It changes when a deploy changes the templates or the built CSS, so browsers holding
    an old ETag get the new HTML instead of a 304 that pairs old markup with new styles.
    """
    base = Path(settings.BASE_DIR)
    files = sorted((base / "templates" / "spectator").glob("*.html"))
    files += [base / "static" / "css" / "tailwind.css"]
    digest = hashlib.sha1(usedforsecurity=False)
    for f in files:
        if f.exists():
            digest.update(f.read_bytes())
    return digest.hexdigest()[:8]


def shared_matches() -> QuerySet[Match]:
    """Quick matches, for someone who has the code."""
    return Match.objects.select_related("team_a", "team_b", "tournament", "toss_winner").filter(
        share_code__isnull=False, hidden=False
    )


def match_etag(**which) -> str | None:
    """The match's version, as one tiny query. None (no ETag) for a match nobody may see.
    `which` is `pk=` for a public match, or `share_code=` for a quick one."""
    matches = shared_matches() if "share_code" in which else visible_matches()
    row = matches.filter(**which).values_list("pk", "version").first()
    return None if row is None else f"m{row[0]}-v{row[1]}-{release()}"


def is_live(match: Match) -> bool:
    return match.status not in FINAL and match.status != Match.Status.SCHEDULED


# --- Live summary ---------------------------------------------------------------------------


def live_screen(match: Match) -> Screen:
    """The scorer's Screen, read-only: the crease is wherever the engine says it is."""
    names = player_names(match)
    screen = Screen(match=match, stage="scheduled", names=names)
    if match.status == Match.Status.SCHEDULED or match.rules_snapshot is None:
        return screen
    state = match_state(match)
    screen.state = state
    if state.finished or match.status in FINAL or match.result_type == Match.ResultType.AWARDED:
        screen.stage = "result"
        screen.crease = Crease()
        return screen
    inn = state.current
    screen.stage = "live"
    screen.crease = Crease(
        striker=inn.striker,
        non_striker=inn.non_striker,
        bowler=inn.current_bowler,
        alone=inn.alone,
    )
    return screen


def announcement(screen: Screen) -> str:
    """One sentence for screen readers when the score changes."""
    if screen.stage == "result":
        return screen.match.result_text or "Match over"
    sc = screen.score
    if sc is None:
        return ""
    text = f"{sc['team']} {sc['runs']} for {sc['wickets']} after {sc['overs']} overs."
    if sc.get("need"):
        text += f" Need {sc['need']} off {sc['balls_left']} balls."
    return text


# --- Scorecard and over by over -------------------------------------------------------------


@dataclass
class BattingRow:
    name: str
    dismissal: str
    runs: int
    balls: int
    fours: int
    sixes: int
    strike_rate: Any
    not_out: bool


@dataclass
class BowlingRow:
    name: str
    overs: str
    maidens: int
    runs: int
    wickets: int
    economy: Any
    wides: int
    no_balls: int


@dataclass
class OverRow:
    number: int  # 1-based
    bowlers: str
    cells: list[Cell]
    runs: int
    wickets: int
    score: str  # team score at the end of the over, e.g. "45/2"


@dataclass
class InningsCard:
    number: int
    team: str
    super_over: bool
    score: str
    overs: str
    max_overs: str
    target: int | None
    extras_total: int
    extras_detail: str
    batting: list[BattingRow] = field(default_factory=list)
    did_not_bat: list[str] = field(default_factory=list)
    bowling: list[BowlingRow] = field(default_factory=list)
    fall_of_wickets: list[dict[str, Any]] = field(default_factory=list)
    partnerships: list[dict[str, Any]] = field(default_factory=list)
    overs_list: list[OverRow] = field(default_factory=list)

    @property
    def title(self) -> str:
        return f"{self.team} · Super over" if self.super_over else self.team


def _extras_detail(inn: InningsState) -> str:
    e = inn.extras
    parts = [
        (label, value)
        for label, value in (
            ("wd", e.wides),
            ("nb", e.no_balls),
            ("b", e.byes),
            ("lb", e.leg_byes),
            ("pen", e.penalties),
        )
        if value
    ]
    return ", ".join(f"{label} {value}" for label, value in parts)


def innings_card(inn: InningsState, state: MatchState, names: dict[int, str], teams) -> InningsCard:
    def name(pid) -> str:
        return names.get(pid, "—")

    bpo = state.rules.balls_per_over
    card = InningsCard(
        number=inn.number,
        team=teams[inn.batting_team],
        super_over=inn.is_super_over,
        score=f"{inn.runs}/{inn.wickets}",
        overs=overs_text(inn.legal_balls, bpo),
        max_overs=overs_text(inn.max_legal_balls, bpo),
        target=inn.target,
        extras_total=inn.extras.total,
        extras_detail=_extras_detail(inn),
    )
    for b in sorted(inn.batters.values(), key=lambda b: b.position):
        card.batting.append(
            BattingRow(
                name=name(b.player),
                dismissal=dismissal_text(b, name),
                runs=b.runs,
                balls=b.balls,
                fours=b.fours,
                sixes=b.sixes,
                strike_rate=strike_rate(b.runs, b.balls),
                not_out=b.status is BatterStatus.BATTING,
            )
        )
    card.did_not_bat = [name(p) for p in inn.batting_lineup if p not in inn.batters]
    for bw in inn.bowlers.values():
        card.bowling.append(
            BowlingRow(
                name=name(bw.player),
                overs=overs_text(bw.legal_balls, bpo),
                maidens=bw.maidens,
                runs=bw.runs,
                wickets=bw.wickets,
                economy=economy(bw.runs, bw.legal_balls, bpo),
                wides=bw.wides,
                no_balls=bw.no_balls,
            )
        )
    card.fall_of_wickets = [
        {
            "score": f"{f.number}-{f.runs}",
            "name": name(f.player),
            "overs": overs_text(f.legal_balls, bpo),
        }
        for f in inn.fall_of_wickets
    ]
    card.partnerships = [
        {
            "wicket": i,
            "batters": [(name(p), p_.contributions.get(p, 0)) for p in p_.batters],
            "runs": p_.runs,
            "balls": p_.balls,
            "unbroken": p_.active and not inn.complete,
        }
        for i, p_ in enumerate(inn.partnerships, start=1)
        if p_.balls or p_.runs or p_.active
    ]
    for o in inn.overs:
        card.overs_list.append(
            OverRow(
                number=o.number + 1,
                bowlers=", ".join(name(b) for b in o.bowlers),
                cells=[delivery_cell(d) for d in inn.deliveries if d.over == o.number],
                runs=o.runs,
                wickets=o.wickets,
                score=f"{o.score}/{o.wickets_total}",
            )
        )
    return card


def scorecard(match: Match) -> list[InningsCard]:
    """Every innings that has started, in order (super overs last)."""
    if match.rules_snapshot is None or not match.is_cricket:
        return []
    state = match_state(match)
    names = player_names(match)
    teams = {match.team_a_id: match.team_a.name, match.team_b_id: match.team_b.name}
    return [
        innings_card(inn, state, names, teams)
        for inn in state.innings
        if inn.deliveries or inn.complete
    ]


# --- The home page's timing tower ----------------------------------------------------------


@dataclass
class TowerRow:
    match: Match
    state: str  # "live" | "next" | "done"
    figure: str  # score, start time, or winner
    detail: str


def _latest_summary(match: Match):
    innings = [i for i in match.innings.all() if hasattr(i, "summary")]
    return innings[-1] if innings else None


def tower_rows(live, upcoming, recent) -> list[TowerRow]:
    """Live matches first, then what's next, then results: one numbered list.

    Scores come from the cached innings summaries, so the tower costs no replays."""
    rows: list[TowerRow] = []
    for m in live:
        if not m.is_cricket:
            s = sport_screen(m)
            figure = "-".join(str(side.score) for side in s.sides)
            rows.append(TowerRow(m, "live", figure, f"{m.get_sport_display()} · {s.label}"))
            continue
        inn = _latest_summary(m)
        bpo = (m.rules_snapshot or {}).get("balls_per_over", 6)
        if inn is None:
            rows.append(TowerRow(m, "live", "Toss", "About to start"))
            continue
        s = inn.summary
        detail = f"{overs_text(s.legal_balls, bpo)} ov · {inn.batting_team.name} batting"
        if m.status == Match.Status.INNINGS_BREAK:
            detail = "Innings break"
        rows.append(TowerRow(m, "live", f"{s.runs}/{s.wickets}", detail))
    for m in upcoming:
        when = timezone.localtime(m.scheduled_at) if m.scheduled_at else None
        rows.append(
            TowerRow(
                m,
                "next",
                when.strftime("%-I:%M %p") if when else "TBC",
                when.strftime("%a %-d %b") if when else (m.venue or "Time to be confirmed"),
            )
        )
    for m in recent:
        drawn = m.result_type == Match.ResultType.TIE
        figure = f"{team_code(m.winner)} won" if m.winner_id else "Draw" if drawn else "No result"
        rows.append(TowerRow(m, "done", figure, m.result_text or "Finished"))
    return rows
