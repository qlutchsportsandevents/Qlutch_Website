"""Tournament leaderboards, read from the cached PlayerMatchStats rows.

Super overs are already excluded from those rows. Rates are computed from totals (not
averaged per match) and only for players over the tournament's minimums, so one lucky
ball can't top the strike-rate board.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import Any

from django.db.models import Count, Sum

from scoring.scorecard import overs_text
from tournaments.models import Tournament

from .models import PlayerMatchStats

TOP = 5
TWO = Decimal("0.01")


@dataclass
class Totals:
    """One player's whole tournament (regulation innings only)."""

    player: int
    name: str
    team: str
    matches: int = 0
    innings: int = 0
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    outs: int = 0
    legal_balls_bowled: int = 0
    runs_conceded: int = 0
    wickets: int = 0
    catches: int = 0
    stumpings: int = 0
    run_outs_direct: int = 0
    run_outs_assist: int = 0
    mvp: Decimal = Decimal(0)

    @property
    def strike_rate(self) -> Fraction | None:
        return Fraction(self.runs * 100, self.balls) if self.balls else None

    def economy(self, bpo: int) -> Fraction | None:
        if not self.legal_balls_bowled:
            return None
        return Fraction(self.runs_conceded * bpo, self.legal_balls_bowled)

    @property
    def dismissals(self) -> int:
        return self.catches + self.stumpings + self.run_outs_direct + self.run_outs_assist


@dataclass
class Board:
    key: str
    title: str
    unit: str  # column heading for the value
    rows: list[dict[str, Any]] = field(default_factory=list)
    note: str = ""


def _two(value: Fraction | None) -> str:
    if value is None:
        return "\u2013"  # en dash
    return str((Decimal(value.numerator) / Decimal(value.denominator)).quantize(TWO, ROUND_HALF_UP))


def tournament_totals(tournament: Tournament) -> list[Totals]:
    sums = (
        PlayerMatchStats.objects.filter(tournament=tournament)
        .values("player_id", "player__display_name", "team__name")
        .annotate(
            matches=Count("match", distinct=True),
            runs=Sum("runs"),
            balls=Sum("balls"),
            fours=Sum("fours"),
            sixes=Sum("sixes"),
            legal_balls_bowled=Sum("legal_balls_bowled"),
            runs_conceded=Sum("runs_conceded"),
            wickets=Sum("wickets"),
            catches=Sum("catches"),
            stumpings=Sum("stumpings"),
            run_outs_direct=Sum("run_outs_direct"),
            run_outs_assist=Sum("run_outs_assist"),
            mvp=Sum("mvp_points"),
        )
    )
    batted = dict(
        PlayerMatchStats.objects.filter(tournament=tournament, batted=True)
        .values("player_id")
        .annotate(n=Count("pk"))
        .values_list("player_id", "n")
    )
    outs = dict(
        PlayerMatchStats.objects.filter(tournament=tournament, out=True)
        .values("player_id")
        .annotate(n=Count("pk"))
        .values_list("player_id", "n")
    )
    out = []
    for row in sums:
        pid = row["player_id"]
        out.append(
            Totals(
                player=pid,
                name=row["player__display_name"],
                team=row["team__name"],
                matches=row["matches"],
                innings=batted.get(pid, 0),
                runs=row["runs"],
                balls=row["balls"],
                fours=row["fours"],
                sixes=row["sixes"],
                outs=outs.get(pid, 0),
                legal_balls_bowled=row["legal_balls_bowled"],
                runs_conceded=row["runs_conceded"],
                wickets=row["wickets"],
                catches=row["catches"],
                stumpings=row["stumpings"],
                run_outs_direct=row["run_outs_direct"],
                run_outs_assist=row["run_outs_assist"],
                mvp=row["mvp"] or Decimal(0),
            )
        )
    return out


# Each ranking: (who qualifies, sort key: best first, value shown, detail shown).
type Ranking = tuple[
    Callable[[Totals], bool],
    Callable[[Totals], tuple],
    Callable[[Totals], str],
    Callable[[Totals], str],
]


def rankings(tournament: Tournament) -> dict[str, Ranking]:
    rules = tournament.rules_or_default
    bpo = rules.balls_per_over
    min_sr, min_econ = rules.min_balls_for_strike_rate, rules.min_balls_for_economy

    def ov(t: Totals) -> str:
        return overs_text(t.legal_balls_bowled, bpo)

    return {
        # Ties: most runs -> faster scorer; most wickets -> cheaper bowler.
        "runs": (
            lambda t: t.runs > 0,
            lambda t: (-t.runs, -(t.strike_rate or 0), t.name),
            lambda t: str(t.runs),
            lambda t: f"{t.balls} balls · SR {_two(t.strike_rate)}",
        ),
        "wickets": (
            lambda t: t.wickets > 0,
            lambda t: (-t.wickets, t.economy(bpo) or 0, t.name),
            lambda t: str(t.wickets),
            lambda t: f"{ov(t)} ov · Econ {_two(t.economy(bpo))}",
        ),
        "strike_rate": (
            lambda t: t.balls >= min_sr,
            lambda t: (-(t.strike_rate or 0), -t.runs, t.name),
            lambda t: _two(t.strike_rate),
            lambda t: f"{t.runs} off {t.balls}",
        ),
        "economy": (
            lambda t: t.legal_balls_bowled >= min_econ,
            lambda t: (t.economy(bpo), -t.wickets, t.name),
            lambda t: _two(t.economy(bpo)),
            lambda t: f"{t.runs_conceded} off {ov(t)} ov",
        ),
        "sixes": (
            lambda t: t.sixes > 0,
            lambda t: (-t.sixes, -t.runs, t.name),
            lambda t: str(t.sixes),
            lambda t: f"{t.runs} runs",
        ),
        "catches": (
            lambda t: t.catches > 0,
            lambda t: (-t.catches, -t.dismissals, t.name),
            lambda t: str(t.catches),
            lambda t: f"{t.dismissals} dismissal{'s' if t.dismissals != 1 else ''}",
        ),
        "fielding": (
            lambda t: t.dismissals > 0,
            lambda t: (-t.dismissals, -t.catches, t.name),
            lambda t: str(t.dismissals),
            lambda t: (
                f"{t.catches} ct, {t.stumpings} st, {t.run_outs_direct + t.run_outs_assist} ro"
            ),
        ),
        "mvp": (
            lambda t: t.matches > 0,
            lambda t: (-t.mvp, -t.runs, -t.wickets, t.name),
            lambda t: str(t.mvp),
            lambda t: f"{t.runs} runs · {t.wickets} wkts",
        ),
    }


BOARDS = [
    ("mvp", "MVP", "Pts"),
    ("runs", "Most runs", "Runs"),
    ("wickets", "Most wickets", "Wkts"),
    ("strike_rate", "Best strike rate", "SR"),
    ("economy", "Best economy", "Econ"),
    ("sixes", "Most sixes", "6s"),
    ("catches", "Most catches", "Ct"),
]


def ranked(tournament: Tournament, key: str, totals: list[Totals] | None = None) -> list[Totals]:
    qualifies, sort_key, _, _ = rankings(tournament)[key]
    totals = tournament_totals(tournament) if totals is None else totals
    return sorted((t for t in totals if qualifies(t)), key=sort_key)


def football_boards(tournament: Tournament, top: int = TOP) -> list[Board]:
    """Goals by scorer, for the goals that were given a name. Own goals don't count."""
    goals: Counter[tuple[str, str]] = Counter()
    penalties: Counter[tuple[str, str]] = Counter()
    shown: dict[tuple[str, str], str] = {}
    matches = tournament.matches.exclude(summary=None).select_related("team_a", "team_b")
    for m in matches:
        teams = {"a": m.team_a.name, "b": m.team_b.name}
        for goal in m.summary["goals"]:
            name = goal["name"].strip()
            if goal["own"] or not name:
                continue
            key = (name.casefold(), teams[goal["side"]])
            shown.setdefault(key, name)
            goals[key] += 1
            penalties[key] += goal["penalty"]
    order = sorted(goals, key=lambda k: (-goals[k], penalties[k], k))
    rows = [
        {
            "rank": i,
            "name": shown[key],
            "team": key[1],
            "value": str(goals[key]),
            "detail": f"{penalties[key]} from the spot" if penalties[key] else "Open play",
        }
        for i, key in enumerate(order[:top], start=1)
    ]
    return [Board("goals", "Top scorers", "Goals", rows)]


def leaderboards(tournament: Tournament, top: int = TOP) -> list[Board]:
    if not tournament.is_cricket:
        return football_boards(tournament, top)
    totals = tournament_totals(tournament)
    ranks = rankings(tournament)
    rules = tournament.rules_or_default
    notes = {
        "strike_rate": f"Minimum {rules.min_balls_for_strike_rate} balls faced",
        "economy": f"Minimum {rules.min_balls_for_economy} balls bowled",
        "mvp": "Batting, bowling and fielding points; super overs not counted",
    }
    boards = []
    for key, title, unit in BOARDS:
        _, _, value, detail = ranks[key]
        rows = [
            {"rank": i, "name": t.name, "team": t.team, "value": value(t), "detail": detail(t)}
            for i, t in enumerate(ranked(tournament, key, totals)[:top], start=1)
        ]
        boards.append(Board(key, title, unit, rows, notes.get(key, "")))
    return boards


def career(profile) -> dict[str, Any]:
    """A player's figures across every match on Qlutch (regulation innings only)."""
    rows = PlayerMatchStats.objects.filter(player=profile)
    sums = rows.aggregate(
        matches=Count("match", distinct=True),
        runs=Sum("runs"),
        balls=Sum("balls"),
        sixes=Sum("sixes"),
        wickets=Sum("wickets"),
        legal_balls_bowled=Sum("legal_balls_bowled"),
        runs_conceded=Sum("runs_conceded"),
        catches=Sum("catches"),
    )
    t = Totals(
        player=profile.pk,
        name=profile.display_name,
        team="",
        **{k: v or 0 for k, v in sums.items()},
    )
    best = rows.order_by("-runs", "balls").values_list("runs", flat=True).first()
    return {
        "matches": t.matches,
        "runs": t.runs,
        "high": best or 0,
        "strike_rate": _two(t.strike_rate),
        "wickets": t.wickets,
        "economy": _two(t.economy(6)),
        "catches": t.catches,
        "sixes": t.sixes,
    }
