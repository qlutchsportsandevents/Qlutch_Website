"""Staff pages: run a tournament from a phone. HTTP only; `services.py` does the work.

Plain forms with post/redirect/get and Django messages, so every action survives a reload
and the back button.
"""

from __future__ import annotations

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Exists, OuterRef, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import User
from core.permissions import ADMIN_GROUP, is_admin
from matches.models import Match, ScorerAssignment

from . import awards as award_services
from . import services
from .control import UNFINISHED, control, counts
from .forms import (
    AddTeamForm,
    AwardOverrideForm,
    FixtureForm,
    FixturePlanForm,
    MvpWeightsForm,
    RulesForm,
    ScorerForm,
    TournamentForm,
)
from .models import Award, Registration, Tournament, TournamentScorer


def staff_required(view):
    @login_required
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not is_admin(request.user):
            raise PermissionDenied("Staff only.")
        return view(request, *args, **kwargs)

    return wrapped


def _tournament(slug: str) -> Tournament:
    return get_object_or_404(Tournament.objects.select_related("rules"), slug=slug)


@staff_required
def index(request):
    tournaments = Tournament.objects.annotate(
        teams=Count(
            "registrations",
            filter=Q(registrations__status=Registration.Status.APPROVED),
            distinct=True,
        ),
        games=Count("matches", distinct=True),
    )
    return render(request, "staff/index.html", {"tournaments": tournaments})


@staff_required
def tournament_new(request):
    form = TournamentForm(request.POST or None)
    rules = RulesForm(request.POST or None)
    if request.method == "POST" and form.is_valid() and rules.is_valid():
        t = services.save_tournament(
            form.save(commit=False), rules.save(commit=False), by=request.user
        )
        messages.success(request, f"{t.name} created. It's hidden until you publish it.")
        return redirect("staff:tournament", slug=t.slug)
    return render(
        request,
        "staff/tournament_form.html",
        {"form": form, "rules": rules, "base": "staff/layout.html"},
    )


@staff_required
def tournament_edit(request, slug: str):
    t = _tournament(slug)
    form = TournamentForm(request.POST or None, instance=t)
    rules = RulesForm(request.POST or None, instance=t.rules_or_default)
    if request.method == "POST" and form.is_valid() and rules.is_valid():
        services.save_tournament(form.save(commit=False), rules.save(commit=False), by=request.user)
        messages.success(request, "Saved. Matches that have had their toss keep their rules.")
        return redirect("staff:tournament", slug=t.slug)
    return render(
        request,
        "staff/tournament_form.html",
        {
            "form": form,
            "rules": rules,
            "tournament": t,
            "tab": "settings",
            "base": "staff/tournament_layout.html",
        },
    )


@staff_required
def tournament(request, slug: str):
    """Sectors until published, then race control. See `control.py`."""
    t = _tournament(slug)
    return render(
        request, "staff/tournament.html", {"tournament": t, "ctl": control(t), "tab": "overview"}
    )


@staff_required
@require_POST
def tournament_publish(request, slug: str):
    t = _tournament(slug)
    try:
        if request.POST.get("action") == "unpublish":
            services.unpublish(t, by=request.user)
            messages.success(request, f"{t.name} is hidden again.")
        else:
            services.publish(t, by=request.user)
            messages.success(request, f"{t.name} is published. Entries are open.")
    except services.TournamentServiceError as exc:
        messages.error(request, exc.message)
    return redirect("staff:tournament", slug=t.slug)


@staff_required
@require_POST
def tournament_status(request, slug: str):
    t = _tournament(slug)
    try:
        services.set_status(t, request.POST.get("status", ""), by=request.user)
    except ValueError:
        messages.error(request, "Pick a status.")
    else:
        messages.success(request, f"{t.name} is now: {t.get_status_display().lower()}.")
    return redirect("staff:tournament", slug=t.slug)


@staff_required
@require_POST
def tournament_scorers(request, slug: str):
    """Add or remove someone who scores every match in this tournament."""
    t = _tournament(slug)
    action = request.POST.get("action")
    try:
        if action == "add":
            form = ScorerForm(request.POST)
            if not form.is_valid():
                messages.error(request, "Enter the scorer's email.")
            else:
                s = services.assign_tournament_scorer(
                    t, form.cleaned_data["email"], by=request.user
                )
                messages.success(request, f"{s.user.email} can score every match in {t.name}.")
        elif action == "remove":
            s = get_object_or_404(TournamentScorer, pk=request.POST.get("scorer"), tournament=t)
            services.remove_tournament_scorer(s, by=request.user)
            messages.success(request, f"{s.user.email} no longer scores the whole tournament.")
    except services.TournamentServiceError as exc:
        messages.error(request, exc.message)
    return redirect("staff:crew", slug=t.slug)


@staff_required
def crew(request, slug: str):
    """Who works this tournament: scorers for every match, matches still without one,
    and the Qlutch admins (they run every tournament)."""
    t = _tournament(slug)
    c = counts(t)
    has_scorer = Exists(ScorerAssignment.objects.filter(match=OuterRef("pk"), active=True))
    uncovered = (
        []
        if c.whole_scorers
        else t.matches.filter(status__in=UNFINISHED)
        .filter(~Q(has_scorer))
        .select_related("team_a", "team_b")
        .order_by("number", "id")
    )
    return render(
        request,
        "staff/crew.html",
        {
            "tournament": t,
            "tab": "crew",
            "scorers": t.scorers.filter(active=True).select_related("user"),
            "uncovered": uncovered,
            "covered": t.matches.filter(scorers__active=True).distinct().count(),
            "admins": services.admins(),
            "admin_group": ADMIN_GROUP,
        },
    )


@staff_required
@require_POST
def admin_action(request, slug: str):
    t = _tournament(slug)
    try:
        if request.POST.get("action") == "add":
            form = ScorerForm(request.POST)
            if not form.is_valid():
                messages.error(request, "Enter their email.")
            else:
                user = services.add_admin(form.cleaned_data["email"], by=request.user)
                messages.success(request, f"{user.email} is now a Qlutch admin.")
        elif request.POST.get("action") == "remove":
            user = get_object_or_404(User, pk=request.POST.get("user"))
            services.remove_admin(user, by=request.user)
            messages.success(request, f"{user.email} is no longer an admin.")
    except services.TournamentServiceError as exc:
        messages.error(request, exc.message)
    return redirect("staff:crew", slug=t.slug)


# --- Teams -----------------------------------------------------------------------------------


@staff_required
def teams(request, slug: str):
    t = _tournament(slug)
    if request.method == "POST" and request.POST.get("action") == "create":
        try:
            reg = services.create_team_for(
                t,
                request.POST.get("name", ""),
                request.POST.get("captain_email", ""),
                by=request.user,
            )
        except services.TournamentServiceError as exc:
            messages.error(request, exc.message)
        else:
            messages.success(request, f"{reg.team.name} made and entered.")
        return redirect("staff:teams", slug=t.slug)
    add = AddTeamForm(request.POST or None, tournament=t)
    if request.method == "POST" and add.is_valid():
        try:
            services.add_registration(t, add.cleaned_data["team"], by=request.user)
        except services.TournamentServiceError as exc:
            messages.error(request, exc.message)
        else:
            messages.success(request, f"{add.cleaned_data['team'].name} entered.")
        return redirect("staff:teams", slug=t.slug)
    regs = (
        t.registrations.select_related("team")
        .annotate(players=Count("squad"))
        .order_by("created_at", "id")
    )
    return render(
        request,
        "staff/teams.html",
        {
            "tournament": t,
            "tab": "teams",
            "regs": regs,
            "add": add,
            "Status": Registration.Status,
            "Payment": Registration.Payment,
            "draw": services.group_draw(t) if t.uses_spin else None,
            "can_move": not t.matches.exclude(status=Match.Status.SCHEDULED).exists(),
        },
    )


@staff_required
@require_POST
def registration_action(request, slug: str, pk: int):
    t = _tournament(slug)
    reg = get_object_or_404(t.registrations.select_related("team"), pk=pk)
    try:
        if status := request.POST.get("status"):
            services.set_registration_status(reg, status, by=request.user)
            messages.success(request, f"{reg.team.name}: {Registration.Status(status).label}.")
        elif payment := request.POST.get("payment"):
            services.set_payment(reg, payment, by=request.user)
            messages.success(request, f"{reg.team.name}: {Registration.Payment(payment).label}.")
        elif group := request.POST.get("group"):
            if group == "spin":
                reg = services.spin_group(reg, by=request.user)
            else:
                reg = services.move_group(reg, group, by=request.user)
            again = " Make the fixtures again to use it." if t.matches.exists() else ""
            messages.success(request, f"{reg.team.name} is in Group {reg.drawn_group}.{again}")
    except services.TournamentServiceError as exc:
        messages.error(request, exc.message)
    except ValueError:
        messages.error(request, "That action isn't available.")
    return redirect("staff:teams", slug=t.slug)


@staff_required
def squad(request, slug: str, pk: int):
    t = _tournament(slug)
    reg = get_object_or_404(t.registrations.select_related("team"), pk=pk)
    players = services.active_players(reg.team)
    if request.method == "POST":
        try:
            ids = [int(x) for x in request.POST.getlist("players")]
            services.set_squad(reg, ids, by=request.user)
        except (ValueError, services.TournamentServiceError) as exc:
            messages.error(request, getattr(exc, "message", "Pick the players again."))
        else:
            messages.success(request, f"{reg.team.name} squad saved ({len(ids)} players).")
            return redirect("staff:teams", slug=t.slug)
    picked = set(reg.squad.values_list("pk", flat=True))
    return render(
        request,
        "staff/squad.html",
        {"tournament": t, "reg": reg, "players": players, "picked": picked},
    )


# --- Fixtures --------------------------------------------------------------------------------


@staff_required
def fixtures(request, slug: str):
    t = _tournament(slug)
    started = t.matches.exclude(status=Match.Status.SCHEDULED).exists()
    form = FixturePlanForm(request.POST or None, tournament=t)
    if request.method == "POST" and form.is_valid():
        try:
            made = services.generate_fixtures(t, form.plan(), by=request.user)
        except services.TournamentServiceError as exc:
            messages.error(request, exc.message)
        else:
            messages.success(request, f"{len(made)} matches made. Assign scorers to each.")
            return redirect("staff:fixtures", slug=t.slug)
    matches = (
        t.matches.select_related("team_a", "team_b", "stage", "group")
        .annotate(scorer_count=Count("scorers", filter=Q(scorers__active=True)))
        .order_by("number", "id")
    )
    return render(
        request,
        "staff/fixtures.html",
        {
            "tournament": t,
            "tab": "fixtures",
            "form": form,
            "matches": matches,
            "started": started,
            "whole_scorers": t.scorers.filter(active=True).count(),
            "draw": services.group_draw(t) if t.uses_spin else None,
        },
    )


def _staff_match(pk: int) -> Match:
    return get_object_or_404(
        Match.objects.select_related("team_a", "team_b", "tournament", "stage", "group"), pk=pk
    )


def _back(match: Match):
    if match.tournament_id:
        return redirect("staff:fixtures", slug=match.tournament.slug)
    return redirect("staff:index")


@staff_required
def match_edit(request, pk: int):
    match = _staff_match(pk)
    initial = {
        "team_a": match.team_a_id,
        "team_b": match.team_b_id,
        "scheduled_at": match.scheduled_at,
        "venue": match.venue,
    }
    form = FixtureForm(request.POST or None, initial=initial, tournament=match.tournament)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            services.update_fixture(
                match,
                team_a=d["team_a"].pk if d["team_a"] else None,
                team_b=d["team_b"].pk if d["team_b"] else None,
                scheduled_at=d["scheduled_at"],
                venue=d["venue"],
                by=request.user,
            )
        except services.TournamentServiceError as exc:
            messages.error(request, exc.message)
        else:
            messages.success(request, "Match saved.")
            return redirect("staff:match", pk=match.pk)
    scorers = match.scorers.filter(active=True).select_related("user")
    whole = (
        match.tournament.scorers.filter(active=True).select_related("user")
        if match.tournament_id
        else TournamentScorer.objects.none()
    )
    return render(
        request,
        "staff/match.html",
        {
            "match": match,
            "form": form,
            "scorer_form": ScorerForm(),
            "scorers": scorers,
            "whole_scorers": whole,
            "editable": match.status == Match.Status.SCHEDULED and not match.balls.exists(),
        },
    )


@staff_required
@require_POST
def match_action(request, pk: int):
    match = _staff_match(pk)
    action = request.POST.get("action")
    try:
        if action == "swap":
            services.swap_sides(match, by=request.user)
            messages.success(request, "Sides swapped.")
        elif action in ("up", "down"):
            services.move_fixture(match, 1 if action == "down" else -1, by=request.user)
            return _back(match)
        elif action == "add_scorer":
            form = ScorerForm(request.POST)
            if not form.is_valid():
                messages.error(request, "Enter the scorer's email.")
            else:
                a = services.assign_scorer(match, form.cleaned_data["email"], by=request.user)
                messages.success(request, f"{a.user.email} can score this match.")
        elif action == "remove_scorer":
            a = get_object_or_404(ScorerAssignment, pk=request.POST.get("assignment"), match=match)
            services.remove_scorer(a, by=request.user)
            messages.success(request, f"{a.user.email} removed.")
    except services.TournamentServiceError as exc:
        messages.error(request, exc.message)
    return redirect("staff:match", pk=match.pk)


# --- Awards and MVP --------------------------------------------------------------------------


@staff_required
def awards(request, slug: str):
    t = _tournament(slug)
    current = {a.kind: a for a in t.awards.select_related("player")}
    computed = award_services.compute_awards(t)
    players = award_services.tournament_players(t)
    rows = [
        {
            "kind": kind,
            "label": label,
            "award": current.get(kind),
            "computed": computed.get(kind),
            "form": AwardOverrideForm(
                initial={"kind": kind}, players=players, auto_id=f"id_{kind}_%s"
            ),
        }
        for kind, label in Award.Kind.choices
    ]
    return render(
        request,
        "staff/awards.html",
        {
            "tournament": t,
            "tab": "finish",
            "rows": rows,
            "closed": t.status == Tournament.Status.COMPLETED,
            "unplayed": t.matches.exclude(status__in=services.FINAL).count(),
            "has_stats": t.player_stats.exists(),
        },
    )


@staff_required
@require_POST
def awards_action(request, slug: str):
    t = _tournament(slug)
    action = request.POST.get("action")
    try:
        if action == "close":
            award_services.close_tournament(t, by=request.user)
            messages.success(request, f"{t.name} is closed. Awards are on the public page.")
        elif action == "override":
            form = AwardOverrideForm(request.POST, players=award_services.tournament_players(t))
            if not form.is_valid():
                messages.error(request, "Pick a player and say why.")
            else:
                d = form.cleaned_data
                a = award_services.override_award(
                    t, d["kind"], d["player"], d["reason"], by=request.user
                )
                messages.success(request, f"{a.get_kind_display()}: {a.player.display_name}.")
        elif action == "clear":
            a = award_services.clear_override(t, request.POST.get("kind", ""), by=request.user)
            messages.success(
                request,
                f"Back to the computed winner: {a.player.display_name}." if a else "Cleared.",
            )
    except services.TournamentServiceError as exc:
        messages.error(request, exc.message)
    except ValueError:
        messages.error(request, "That award isn't available.")
    return redirect("staff:awards", slug=t.slug)


@staff_required
def mvp(request, slug: str):
    t = _tournament(slug)
    form = MvpWeightsForm(request.POST or None, weights=t.rules_or_default.mvp())
    if request.method == "POST" and form.is_valid():
        n = award_services.set_mvp_weights(t, form.weights(), by=request.user)
        messages.success(
            request, f"MVP weights saved. {n} played match{'es' if n != 1 else ''} re-scored."
        )
        return redirect("staff:awards", slug=t.slug)
    return render(request, "staff/mvp.html", {"tournament": t, "form": form})
