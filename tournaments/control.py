"""What a tournament needs next, for the staff tournament page.

Before it is published the page walks staff through six sectors (setup, teams, fixtures,
crew, publish, finish) and leads with the next one. When captains spin for their group,
publishing comes before teams and fixtures, because the fixtures need the spins. Once
published it becomes race control: a list of flags to clear, worst first, and today's
matches. Both read the same numbers, worked out once here so the view and the tests agree.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.db.models import Exists, OuterRef, Q
from django.urls import reverse
from django.utils import timezone

from matches.models import Match, ScorerAssignment

from .models import Registration, Tournament
from .services import group_draw

UNFINISHED = (Match.Status.SCHEDULED, Match.Status.LIVE, Match.Status.INNINGS_BREAK)
PLAYING = (Match.Status.LIVE, Match.Status.INNINGS_BREAK)


@dataclass
class Counts:
    approved: int
    pending: int
    unpaid: int
    matches: int
    finished: int
    unfinished: int
    no_scorer: int
    whole_scorers: int
    to_spin: int  # approved teams without a group, when captains spin for one

    @property
    def all_played(self) -> bool:
        return self.matches > 0 and self.unfinished == 0


@dataclass
class Sector:
    key: str
    name: str
    done: bool
    summary: str
    url: str
    # The "next" card, when this sector is the next one.
    headline: str = ""
    detail: str = ""
    action: str = ""


@dataclass
class Flag:
    level: str  # "red": match day breaks without it; "yellow": needs doing; "done": all clear
    title: str
    detail: str
    url: str = ""
    action: str = ""


@dataclass
class Control:
    tournament: Tournament
    counts: Counts
    sectors: list[Sector]
    flags: list[Flag] = field(default_factory=list)
    today: list[Match] = field(default_factory=list)
    next_match: Match | None = None

    @property
    def mode(self) -> str:
        """ "setup" until published, then "control"."""
        return "setup" if self.tournament.status == Tournament.Status.DRAFT else "control"

    @property
    def next(self) -> Sector | None:
        return next((s for s in self.sectors[1:] if not s.done), None)

    @property
    def position(self) -> int:
        """1-based number of the next sector, for "sector 2 of 6"."""
        n = self.next
        return self.sectors.index(n) + 1 if n else len(self.sectors)

    @property
    def status_words(self) -> str:
        return self.tournament.status_words


def _plural(n: int, word: str, plural: str | None = None) -> str:
    return f"{n} {word if n == 1 else (plural or word + 's')}"


def counts(t: Tournament) -> Counts:
    regs = t.registrations.all()
    approved = regs.filter(status=Registration.Status.APPROVED)
    has_scorer = Exists(ScorerAssignment.objects.filter(match=OuterRef("pk"), active=True))
    unfinished = t.matches.filter(status__in=UNFINISHED)
    whole = t.scorers.filter(active=True).count()
    return Counts(
        approved=approved.count(),
        pending=regs.filter(status=Registration.Status.PENDING).count(),
        unpaid=(
            approved.filter(payment_status=Registration.Payment.UNPAID).count()
            if t.entry_fee
            else 0
        ),
        matches=t.matches.count(),
        finished=t.matches.exclude(status__in=UNFINISHED).count(),
        unfinished=unfinished.count(),
        no_scorer=0 if whole else unfinished.filter(~Q(has_scorer)).count(),
        whole_scorers=whole,
        to_spin=approved.filter(drawn_group="").count() if t.uses_spin else 0,
    )


def _sectors(t: Tournament, c: Counts) -> list[Sector]:
    rules = t.rules_or_default
    url = lambda name: reverse(f"staff:{name}", args=[t.slug])  # noqa: E731
    places = (t.max_teams - c.approved) if t.max_teams else 0
    published = t.status != Tournament.Status.DRAFT

    wanted = places if t.max_teams else max(2 - c.approved, 0)
    if c.pending:
        teams_head = f"Approve {_plural(c.pending, 'team')}"
    elif c.approved:
        teams_head = f"Add {_plural(wanted, 'more team')}"
    else:
        teams_head = f"Add {_plural(wanted, 'team')}"
    teams_detail = (
        f"{c.approved} of {t.max_teams} places taken." if t.max_teams else f"{c.approved} in."
    )
    if c.unpaid:
        teams_detail += f" {c.unpaid} {'hasn' if c.unpaid == 1 else 'haven'}'t paid yet."
    if not published:
        teams_detail += " Publish to let captains enter their own teams."

    if c.to_spin and published:
        fixtures_detail = (
            f"{_plural(c.to_spin, 'captain')} still to spin for a group."
            " Wait for them, or spin for them on the Teams page."
        )
    elif t.uses_spin:
        fixtures_detail = (
            f"{_plural(c.approved, 'team')} in. Qlutch uses the groups the captains spun;"
            " you can move matches after."
        )
    else:
        fixtures_detail = (
            f"{_plural(c.approved, 'team')} in. Qlutch draws the groups and the order of play;"
            " you can move matches after."
        )

    sectors = [
        Sector(
            "setup",
            "Setup",
            True,
            rules.played_as,
            url("tournament_edit"),
        ),
        Sector(
            "teams",
            "Teams",
            c.approved >= 2 and not c.pending and places <= 0,
            f"{c.approved} of {t.max_teams}" if t.max_teams else _plural(c.approved, "team"),
            url("teams"),
            teams_head,
            teams_detail,
            "Open teams",
        ),
        Sector(
            "fixtures",
            "Fixtures",
            c.matches > 0,
            _plural(c.matches, "match", "matches") if c.matches else "Not made",
            url("fixtures"),
            "Make the fixtures",
            fixtures_detail,
            "Make fixtures",
        ),
        Sector(
            "crew",
            "Crew",
            bool(c.whole_scorers) or (c.matches > 0 and c.no_scorer == 0),
            (
                _plural(c.whole_scorers, "scorer")
                if c.whole_scorers
                else (f"{c.no_scorer} without a scorer" if c.no_scorer else "No scorers")
            ),
            url("crew"),
            "Pick your scorers",
            "Nobody can score on match day yet. Add one person for every match, or one per match.",
            "Open crew",
        ),
        Sector(
            "publish",
            "Publish",
            published and t.is_public,
            "Hidden" if not published else ("Public" if t.is_public else "Unlisted"),
            url("tournament_publish"),
            "Publish it",
            (
                "Captains can enter their own teams and spin for their group. Make the fixtures"
                " once they have."
                if t.uses_spin and not c.matches
                else "Fans see the fixtures and live scores, and captains can enter their own"
                " teams. The status then moves by itself: live at the first ball, finished when"
                " you close it."
            ),
            "Publish",
        ),
        Sector(
            "finish",
            "Finish",
            t.status == Tournament.Status.COMPLETED,
            "Closed" if t.status == Tournament.Status.COMPLETED else "After the final",
            url("awards"),
            "Close the tournament",
            (
                "Every match is done. Check the awards, then close it to crown the champions."
                if t.is_cricket
                else "Every match is done. Close it to crown the champions."
            ),
            "Awards and close" if t.is_cricket else "Finish",
        ),
    ]
    if t.uses_spin:
        # Captains enter and spin once it's published, and the fixtures need their groups.
        order = ["setup", "crew", "publish", "teams", "fixtures", "finish"]
        sectors.sort(key=lambda s: order.index(s.key))
    return sectors


def _flags(t: Tournament, c: Counts) -> list[Flag]:
    url = lambda name: reverse(f"staff:{name}", args=[t.slug])  # noqa: E731
    if t.status == Tournament.Status.COMPLETED:
        shown = "Champions and awards are" if t.is_cricket else "The results are"
        return [Flag("done", "Finished and closed", f"{shown} on the public page.")]
    flags: list[Flag] = []
    if c.no_scorer:
        flags.append(
            Flag(
                "red",
                f"{_plural(c.no_scorer, 'match', 'matches')} without a scorer",
                "Nobody can score them on the day.",
                url("crew"),
                "Add",
            )
        )
    elif not c.matches and not c.whole_scorers:
        flags.append(
            Flag(
                "yellow",
                "No scorers yet",
                "Add them now or after the fixtures.",
                url("crew"),
                "Add",
            )
        )
    if c.pending:
        flags.append(
            Flag(
                "yellow",
                f"{_plural(c.pending, 'team')} waiting for approval",
                "Their captains can't spin until you do.",
                url("teams"),
                "Review",
            )
        )
    if c.unpaid:
        flags.append(
            Flag(
                "yellow",
                f"{c.unpaid} {'team hasn' if c.unpaid == 1 else 'teams haven'}'t paid",
                f"₹{t.entry_fee:,.0f} each",
                url("teams"),
                "View",
            )
        )
    if c.to_spin and not c.matches:
        draw = group_draw(t)
        flags.append(
            Flag(
                "yellow",
                f"{_plural(c.to_spin, 'captain')} still to spin",
                " · ".join(f"Group {g.name} {len(g.entries)} of {g.places}" for g in draw.groups),
                url("teams"),
                "View",
            )
        )
    if not c.matches:
        places = (t.max_teams - c.approved) if t.max_teams else 0
        detail = f"{_plural(places, 'place')} still open" if places > 0 else "Teams are in"
        if c.approved < 2:
            detail = "Needs at least 2 approved teams"
        flags.append(Flag("yellow", "Fixtures not made", detail, url("fixtures"), "Make"))
    if c.all_played:
        flags.append(
            Flag(
                "yellow",
                "Every match is done",
                "Check the awards and close the tournament."
                if t.is_cricket
                else "Close the tournament.",
                url("awards"),
                "Close",
            )
        )
    if not t.is_public:
        flags.append(
            Flag(
                "yellow",
                "Hidden from the public",
                "Fans can't find it.",
                url("tournament_edit"),
                "Show",
            )
        )
    if not flags:
        flags.append(Flag("done", "All clear", "Nothing needs you right now."))
    return flags


def _today(t: Tournament) -> tuple[list[Match], Match | None]:
    now = timezone.localtime()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start.replace(hour=23, minute=59, second=59)
    base = t.matches.select_related("team_a", "team_b").prefetch_related("scorers__user")
    today = list(
        base.filter(
            Q(status__in=PLAYING)
            | Q(status=Match.Status.SCHEDULED, scheduled_at__range=(start, end))
            | Q(status=Match.Status.COMPLETED, scheduled_at__range=(start, end))
        ).order_by("scheduled_at", "number", "id")
    )
    next_match = None
    if not any(m.status != Match.Status.COMPLETED for m in today):
        next_match = (
            base.filter(status=Match.Status.SCHEDULED)
            .filter(Q(scheduled_at__gt=end) | Q(scheduled_at=None))
            .order_by("scheduled_at", "number", "id")
            .first()
        )
    for m in [*today, next_match]:
        if m is not None:
            m.crew = [a.user for a in m.scorers.all() if a.active]
    return today, next_match


def control(t: Tournament) -> Control:
    c = counts(t)
    ctl = Control(t, c, _sectors(t, c))
    if ctl.mode == "control":
        ctl.flags = _flags(t, c)
        ctl.today, ctl.next_match = _today(t)
    return ctl
