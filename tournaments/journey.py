"""The captain's way in: sign in, name your team, spin for your group.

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

STEPS = ("Sign in", "Name your team", "Spin")
#: Where captains don't spin: a league, a knockout, or staff make the groups.
NO_SPIN = (*STEPS[:2], "Enter")
SIGN_IN, NAME_TEAM, SPIN = range(3)


@dataclass
class Action:
    label: str
    url: str
    primary: bool = True
    #: WhatsApp and the like open on their own.
    external: bool = False
    #: "name" asks for a team name first; "enter" takes a place for `team`. Both post to `url`.
    form: str = ""
    team: Team | None = None
    #: Where a new team's captain goes next.
    next: str = ""


@dataclass
class Journey:
    step: int
    title: str
    text: str
    action: Action | None = None
    #: A quieter second thing to do.
    more: Action | None = None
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
                    "tick_x": f"{187.5 + half + 18 * scale:.1f}",
                    "tick_y": f"{y - 4 * scale:.1f}",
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
_MARKS = ((316, 1.15), (218, 0.92), (128, 0.78))


def _half_width(y: float) -> float:
    return 61.5 + (y - 62) * 0.2525


def _ball_at(i: int) -> tuple[float, float, float]:
    y, scale = _MARKS[i]
    return 187.5 - _half_width(y) + 2, y - 4, 0.56 * scale


def whatsapp(message: str, t: Tournament | None = None) -> str:
    """A chat with whoever runs `t` (Qlutch, when it isn't about one tournament)."""
    number, name = (t.whatsapp, t.run_by) if t else (settings.QLUTCH_WHATSAPP, "Qlutch")
    return f"https://wa.me/{number}?text={quote(f'Hi {name}, {message}')}"


def captained_by(user):
    return Team.objects.filter(
        memberships__player__user=user,
        memberships__role=TeamMembership.Role.CAPTAIN,
        memberships__status=TeamMembership.Status.ACTIVE,
    ).order_by("name")


def open_tournaments():
    """Qlutch's own, taking entries now, soonest first. `places_left` is None with no limit."""
    rows = list(
        Tournament.objects.filter(
            status=Tournament.Status.REGISTRATION,
            is_public=True,
            matches=None,
            organiser=None,
        )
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


def _steps(tournaments: list[Tournament]) -> tuple[str, ...]:
    """Nobody is promised a spin when no open tournament has one."""
    return STEPS if not tournaments or any(t.uses_spin for t in tournaments) else NO_SPIN


def ready(t: Tournament, team: Team) -> Journey:
    """One button from a place in `t`, which needs its `places_left`."""
    steps = _steps([t])
    if t.places_left == 0:
        ask = whatsapp(f"{team.name} wants to play {t.name}. Has a place opened up?", t)
        text = "Message us: a place may open up, and we'll tell you about the next one."
        action = Action(f"WhatsApp {t.run_by}", ask, primary=False, external=True)
        return Journey(SPIN, f"{t.name} is full", text, action, steps=steps)
    button = Action(
        "Enter and spin" if t.uses_spin else f"Enter {team.name}",
        entry_url(t),
        form="enter",
        team=team,
    )
    title = "Spin for your group" if t.uses_spin else "Enter your team"
    return Journey(SPIN, title, f"{about(t)} {LATER}", button, steps=steps)


LATER = "You can add your players later."


def _entry(reg: Registration) -> Journey:
    """Where one entry stands."""
    t, team = reg.tournament, reg.team
    steps = _steps([t])
    overview = reverse("tournaments:overview", args=[t.slug])
    ask = Action(f"WhatsApp {t.run_by}", "", primary=False, external=True)

    if reg.status == Registration.Status.PENDING:
        # Entered by staff, or before captains took their own places.
        if t.takes_entries:
            t.places_left = services.places_left(t)
            journey = ready(t, team)
            journey.reg = reg
            return journey
        ask.url = whatsapp(f"is {team.name} in {t.name}?", t)
        text = f"{team.name} isn't confirmed for {t.name} yet. Message us to sort it out."
        return Journey(SPIN, f"Now it's with {t.run_by}", text, ask, reg=reg, steps=steps)

    if reg.status != Registration.Status.APPROVED:
        ask.url = whatsapp(f"I have a question about {team.name}'s entry in {t.name}.", t)
        title = (
            "This entry was withdrawn"
            if reg.status == Registration.Status.WITHDRAWN
            else "This entry wasn't accepted"
        )
        text = f"{team.name} isn't in {t.name}. Message us if that looks wrong."
        return Journey(SPIN, title, text, ask, reg=reg, steps=steps)

    if t.uses_spin and not reg.drawn_group and services.spin_open(t):
        spin = _with(reverse("tournaments:spin", args=[t.slug]), team=team.pk)
        return Journey(
            SPIN,
            "You're in. Bowl for your group",
            f"One ball decides where {team.name} starts in {t.name}: Group A or Group B.",
            Action("Spin for your group", spin),
            reg=reg,
        )

    action, more, fee = Action("See the tournament", overview, primary=False), None, ""
    if t.entry_fee and reg.payment_status == Registration.Payment.UNPAID:
        fee = f" Your entry fee is {rupees(t.entry_fee)}: message us to pay it."
        more = action
        hello = f"I want to pay the entry fee for {team.name} in {t.name}."
        action = Action("WhatsApp us to pay", whatsapp(hello, t), primary=False, external=True)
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
        title = f"Group {reg.drawn_group} it is"
        return Journey(SPIN, title, text + fee, action, more, reg=reg, done=True, steps=steps)
    text = (
        "The fixtures are out."
        if t.matches.exists()
        else f"{t.run_by} makes the fixtures once entries close."
    )
    text = f"{team.name} is in {t.name}. {text}{fee}"
    return Journey(SPIN, "You're in", text, action, more, reg=reg, done=True, steps=steps)


def _and(names: list[str]) -> str:
    return " and ".join(filter(None, [", ".join(names[:-1]), names[-1]]))


def _urgency(j: Journey) -> tuple:
    """Spin first, then not in yet, then in, then the entries that went nowhere."""
    S = Registration.Status
    refused = j.reg.status not in (S.PENDING, S.APPROVED)
    return (refused, j.done, j.reg.status != S.APPROVED, j.reg.pk)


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
            steps=_steps(open_now),
        )

    teams = list(captained_by(user))
    if not teams:
        return _unnamed(open_now)

    entries = [
        _entry(r)
        for r in Registration.objects.filter(team__in=teams, tournament__is_public=True)
        .exclude(tournament__status__in=(Tournament.Status.DRAFT, Tournament.Status.COMPLETED))
        .exclude(tournament__organiser__is_active=False)
        .select_related("tournament__organiser", "team")
    ]
    entries.sort(key=_urgency)
    entered = {j.reg.tournament_id for j in entries}
    open_now = [t for t in open_now if t.pk not in entered]

    chosen = next((j for j in entries if str(j.reg.pk) == entry), None)
    if chosen is None and entries and not (_urgency(entries[0])[0] and open_now):
        chosen = entries[0]
    if chosen is None:
        chosen = _no_entry(teams, open_now)
    # With one to enter, the step itself already says everything about it.
    chosen.open = [] if chosen.reg is None and len(open_now) == 1 else open_now
    chosen.others = [j for j in entries if j is not chosen]
    return chosen


def name_team(t: Tournament) -> Journey:
    """Name the team and go straight on to the spin of `t`."""
    button = Action("Next: spin" if t.uses_spin else "Enter", entry_url(t), form="name")
    text = f"{about(t)} {LATER}"
    return Journey(NAME_TEAM, "Name your team", text, button, steps=_steps([t]))


def _unnamed(open_now: list[Tournament]) -> Journey:
    """Signed in, and no team yet."""
    if len(open_now) == 1 and open_now[0].places_left != 0:
        return name_team(open_now[0])  # the step says everything about the one that's open
    text = f"Then pick a tournament. {LATER}" if open_now else LATER
    button = Action("Save", reverse("teams:new"), form="name", next=reverse("captain"))
    return Journey(NAME_TEAM, "Name your team", text, button, open=open_now, steps=_steps(open_now))


def _no_entry(teams: list[Team], open_now: list[Tournament]) -> Journey:
    """A team, and no entry yet."""
    team = teams[0] if len(teams) == 1 else None
    steps = _steps(open_now)
    if len(open_now) == 1:
        t = open_now[0]
        fit = [x for x in teams if x.sport == t.sport]
        if not fit and t.places_left != 0:
            return name_team(t)  # their team plays something else
        team = fit[0] if len(fit) == 1 else None
        if team or t.places_left == 0:
            return ready(t, team or teams[0])
        return Journey(SPIN, t.name, about(t), Action("Pick your team", entry_url(t)), steps=steps)
    if any(t.places_left != 0 for t in open_now):
        who = team.name if team else "your team"
        return Journey(SPIN, "Pick a tournament", f"Choose where {who} plays.", steps=steps)
    if open_now:
        title = "Every tournament is full"
        text = "Message us: a place may open up, and we'll tell you about the next one."
    else:
        title = "No tournament is open yet"
        text = "Your team is ready. The next tournament shows up here as soon as entries open."
    ask = whatsapp(f"{team.name if team else 'my team'} wants to play. What's next?")
    action = Action("WhatsApp Qlutch", ask, primary=False, external=True)
    return Journey(SPIN, title, text, action, steps=steps)
