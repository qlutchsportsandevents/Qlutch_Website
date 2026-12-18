"""The captain's way in: sign in, make a team, enter, get approved, spin.

Works out which step a captain is on and what they do next. The captain page (/captain/)
draws it as a pitch; the account page shows the same next step in words.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import quote, urlencode

from django.conf import settings
from django.db.models import Count, Q
from django.urls import reverse

from teams.models import Team, TeamMembership

from . import services
from .models import Registration, Tournament

STEPS = ("Sign in", "Make your team", "Enter", "Get approved", "Spin")
SIGN_IN, MAKE_TEAM, ENTER, APPROVAL, SPIN = range(5)


@dataclass
class Action:
    label: str
    url: str
    primary: bool = True
    #: WhatsApp and the like open on their own.
    external: bool = False


@dataclass
class Journey:
    step: int
    title: str
    text: str
    action: Action | None = None
    reg: Registration | None = None
    #: The last step is behind them.
    done: bool = False
    steps: tuple[str, ...] = STEPS
    #: Tournaments taking entries that none of their teams is in.
    open: list[Tournament] = field(default_factory=list)
    #: Their other entries, most urgent first.
    others: list[Journey] = field(default_factory=list)

    @property
    def marks(self) -> list[dict]:
        """The steps as painted on the pitch: in perspective, nearest first. Numbers are
        strings so no locale can put a comma in the SVG."""
        marks = []
        for i, (name, (y, scale)) in enumerate(zip(self.steps, _MARKS, strict=False)):
            half = _half_width(y)
            marks.append(
                {
                    "name": name,
                    "state": "ok" if self.done or i < self.step else "on" if i == self.step else "",
                    "y": f"{y}",
                    "left": f"{187.5 - half:.1f}",
                    "right": f"{187.5 + half:.1f}",
                    "text_y": f"{y - 10 * scale:.1f}",
                    "tick_x": f"{187.5 + half - 30 * scale:.1f}",
                    "tick_y": f"{y - 19 * scale:.1f}",
                    "scale": f"{scale}",
                }
            )
        return marks

    @property
    def ball(self) -> dict[str, str]:
        """Where the ball sits, and the mark it hops from when the page opens."""
        to = min(self.step, len(self.steps) - 1)
        x, y, s = _ball_at(to)
        fx, fy, fs = _ball_at(max(to - 1, 0))
        return {
            "to": f"translate({x:.1f}px, {y:.1f}px) scale({s:.2f})",
            "from": f"translate({fx:.1f}px, {fy:.1f}px) scale({fs:.2f})",
            "mid": f"translate({(x + fx) / 2:.1f}px, {min(y, fy) - 34:.1f}px) "
            f"scale({(s + fs) / 2 + 0.1:.2f})",
            "hops": "1" if to else "",
        }


#: (y, scale) of each mark on the 375-wide pitch, nearest the captain first.
_MARKS = ((398, 1.1), (318, 0.9), (244, 0.8), (176, 0.72), (112, 0.66))


def _half_width(y: float) -> float:
    return 61.5 + (y - 62) * 0.2525


def _ball_at(i: int) -> tuple[float, float, float]:
    y, scale = _MARKS[i]
    return 187.5 - _half_width(y) + 2, y - 4, 0.56 * scale


def whatsapp(message: str) -> str:
    return f"https://wa.me/{settings.QLUTCH_WHATSAPP}?text={quote(message)}"


def captained_by(user):
    return Team.objects.filter(
        memberships__player__user=user,
        memberships__role=TeamMembership.Role.CAPTAIN,
        memberships__status=TeamMembership.Status.ACTIVE,
    ).order_by("name")


def open_tournaments():
    """Taking entries now, soonest first, with `places_left` (None when there's no limit)."""
    rows = list(
        Tournament.objects.filter(status=Tournament.Status.REGISTRATION, is_public=True)
        .annotate(
            approved=Count(
                "registrations",
                filter=Q(registrations__status=Registration.Status.APPROVED),
                distinct=True,
            )
        )
        .order_by("starts_on", "id")
    )
    for t in rows:
        t.places_left = max(t.max_teams - t.approved, 0) if t.max_teams else None
    return rows


def rupees(amount) -> str:
    return f"₹{amount:,.0f}"


def about(t: Tournament) -> str:
    """What a captain asks first: when, where, how much, and is there room."""
    when = f" on {t.starts_on:%-d %b}" if t.starts_on else ""
    where = f" at {t.venue}" if t.venue else ""
    first = f"{t.name}{when}{where}." if when or where else f"{t.name} is open."
    parts = []
    if t.entry_fee:
        parts.append(f"{rupees(t.entry_fee)} a team")
    if t.places_left is not None:
        s = "" if t.places_left == 1 else "s"
        parts.append(f"{t.places_left} place{s} left")
    return f"{first} {', '.join(parts)}." if parts else first


def _with(url: str, **query) -> str:
    return f"{url}?{urlencode(query)}"


def entry_url(t: Tournament, team: Team | None = None) -> str:
    url = reverse("tournaments:register", args=[t.slug])
    return _with(url, team=team.pk) if team else url


def _entry(reg: Registration) -> Journey:
    """Where one entry stands."""
    t, team = reg.tournament, reg.team
    steps = STEPS if t.uses_spin else STEPS[:SPIN]
    overview = reverse("tournaments:overview", args=[t.slug])
    ask = Action("WhatsApp Qlutch", "", primary=False, external=True)

    if reg.status == Registration.Status.PENDING:
        ask.url = whatsapp(f"Hi Qlutch, I've entered {team.name} in {t.name}.")
        approved = t.registrations.filter(status=Registration.Status.APPROVED).count()
        if t.max_teams and approved >= t.max_teams:
            text = (
                f"All {t.max_teams} places in {t.name} are taken right now. "
                "Ask us before you pay: one may open up."
            )
        else:
            fee = t.entry_fee and reg.payment_status == Registration.Payment.UNPAID
            text = (
                f"Your entry fee is {rupees(t.entry_fee)}, paid to Qlutch. "
                "Once it's in and you're approved, "
                if fee
                else "We're checking your entry. Once you're approved, "
            )
            text += "your spin opens here." if t.uses_spin else "your place is confirmed here."
        return Journey(APPROVAL, "Now it's with Qlutch", text, ask, reg, steps=steps)

    if reg.status != Registration.Status.APPROVED:
        ask.url = whatsapp(f"Hi Qlutch, I have a question about {team.name}'s entry in {t.name}.")
        title = (
            "This entry was withdrawn"
            if reg.status == Registration.Status.WITHDRAWN
            else "This entry wasn't accepted"
        )
        text = f"{team.name} isn't in {t.name}. Message us if that looks wrong."
        return Journey(APPROVAL, title, text, ask, reg, steps=steps)

    if t.uses_spin and not reg.drawn_group and services.spin_open(t):
        spin = _with(reverse("tournaments:spin", args=[t.slug]), team=team.pk)
        return Journey(
            SPIN,
            "You're in. Bowl for your group",
            f"One ball decides where {team.name} starts in {t.name}: Group A or Group B.",
            Action("Spin for your group", spin),
            reg,
        )

    see = Action("See the tournament", overview, primary=False)
    last = len(steps) - 1
    if reg.drawn_group:
        rivals = list(
            t.registrations.filter(status=Registration.Status.APPROVED, drawn_group=reg.drawn_group)
            .exclude(pk=reg.pk)
            .order_by("team__name")
            .values_list("team__name", flat=True)
        )
        text = (
            f"{team.name} plays {_and(rivals)}."
            if rivals
            else "You're the first team in. Your opponents join as their captains spin."
        )
        return Journey(
            last, f"Group {reg.drawn_group} it is", text, see, reg, done=True, steps=steps
        )
    text = (
        "The fixtures are out."
        if t.matches.exists()
        else "Qlutch makes the fixtures once entries close."
    )
    return Journey(
        last, "You're in", f"{team.name} is in {t.name}. {text}", see, reg, done=True, steps=steps
    )


def _and(names: list[str]) -> str:
    return " and ".join(filter(None, [", ".join(names[:-1]), names[-1]]))


def _urgency(j: Journey) -> tuple:
    """Spin first, then waiting, then in, then the entries that went nowhere."""
    S = Registration.Status
    refused = j.reg.status not in (S.PENDING, S.APPROVED)
    return (refused, j.done, -j.step, j.reg.tournament.starts_on is None, j.reg.pk)


def captain_journey(user, entry: str = "") -> Journey:
    """Where this visitor is on the way in. `entry` picks one of their own entries."""
    open_now = open_tournaments()
    here = reverse("captain")
    if not user.is_authenticated:
        return Journey(
            SIGN_IN,
            "Bring your team to Qlutch",
            "Sign in once. Your players don't need to.",
            Action("Sign in with Google", _with(reverse("login"), next=here)),
            open=open_now,
        )

    teams = list(captained_by(user))
    if not teams:
        # With one tournament open, the new team goes straight on to its entry.
        then = entry_url(open_now[0]) if len(open_now) == 1 else here
        return Journey(
            MAKE_TEAM,
            "Make your team",
            "Give it a name, then type in your players. They need no accounts.",
            Action("Make your team", _with(reverse("teams:new"), next=then)),
            open=open_now,
        )

    entries = [
        _entry(r)
        for r in Registration.objects.filter(team__in=teams, tournament__is_public=True)
        .exclude(tournament__status__in=(Tournament.Status.DRAFT, Tournament.Status.COMPLETED))
        .select_related("tournament", "team")
    ]
    entries.sort(key=_urgency)
    entered = {j.reg.tournament_id for j in entries}
    open_now = [t for t in open_now if t.pk not in entered]

    chosen = next((j for j in entries if str(j.reg.pk) == entry), None)
    if chosen is None and entries and not (_urgency(entries[0])[0] and open_now):
        chosen = entries[0]
    if chosen is None:
        chosen = _ready(teams, open_now)
    # With one to enter, the step itself already says everything about it.
    chosen.open = [] if chosen.reg is None and len(open_now) == 1 else open_now
    chosen.others = [j for j in entries if j is not chosen]
    return chosen


def _ready(teams: list[Team], open_now: list[Tournament]) -> Journey:
    """A team, and no entry yet."""
    team = teams[0] if len(teams) == 1 else None
    who = team.name if team else "your team"
    if len(open_now) == 1 and open_now[0].places_left != 0:
        t = open_now[0]
        return Journey(
            ENTER,
            "Enter a tournament",
            about(t),
            Action(f"Enter {who}", entry_url(t, team)),
        )
    if any(t.places_left != 0 for t in open_now):
        return Journey(ENTER, "Enter a tournament", f"Pick one for {who}.")
    if open_now:
        title = f"{open_now[0].name} is full" if len(open_now) == 1 else "Every tournament is full"
        text = "Message us: a place may open up, and we'll tell you about the next one."
    else:
        title = "No tournament is open yet"
        text = "Your team is ready. The next tournament shows up here as soon as entries open."
    ask = whatsapp(f"Hi Qlutch, {team.name if team else 'my team'} wants to play. What's next?")
    return Journey(ENTER, title, text, Action("WhatsApp Qlutch", ask, primary=False, external=True))
