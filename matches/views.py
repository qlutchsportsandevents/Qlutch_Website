"""Scorer screens. HTTP only: check permissions, call a service, render the screen.

Every POST answers with the whole scorer panel, so HTMX swaps it in place; without
JavaScript the same forms post and render the full page.
"""

from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_POST

from core.permissions import can_score, is_admin, scorer_matches
from scoring import ScoringError, apply

from . import services
from .engine_io import match_state
from .models import Match
from .scorer import BallForm, build_screen, ends_innings, friendly_error, player_names


def _match_for_scorer(request, pk: int) -> Match:
    match = get_object_or_404(Match.objects.select_related("team_a", "team_b", "tournament"), pk=pk)
    if not can_score(request.user, match):
        raise PermissionDenied("You are not a scorer for this match.")
    if request.method == "POST" and not match.is_cricket:
        raise Http404("Only cricket is scored here.")
    return match


def _render(request, match: Match, screen, status: int = 200):
    template = "scorer/_panel.html" if request.htmx else "scorer/screen.html"
    return render(request, template, {"s": screen, "match": match}, status=status)


@login_required
@require_GET
def my_matches(request):
    # Imported results (scored elsewhere, final scores only) can never be scored here.
    matches = Match.objects.select_related("team_a", "team_b", "tournament").exclude(
        Q(team_a=None) | Q(team_b=None) | Q(imported_scores__isnull=False)
    )
    # Other people's quick matches are theirs to score, not Qlutch's.
    matches = matches.filter(Q(share_code=None) | Q(created_by=request.user))
    if not is_admin(request.user):
        matches = matches.filter(scorer_matches(request.user)).distinct()
    live = [m for m in matches if m.status not in (Match.Status.COMPLETED, Match.Status.ABANDONED)]
    done = [m for m in matches if m not in live][-10:]
    return render(request, "scorer/my_matches.html", {"live": live, "done": done})


@login_required
@require_GET
def screen(request, pk: int):
    match = _match_for_scorer(request, pk)
    if not match.is_cricket:
        return render(request, "scorer/in_the_app.html", {"match": match})
    return _render(request, match, build_screen(match, request.GET))


@login_required
@require_POST
def squad(request, pk: int):
    match = _match_for_scorer(request, pk)
    try:
        team_id = int(request.POST.get("team", ""))
        playing = [int(p) for p in request.POST.getlist("players")]
    except ValueError:
        return _render(request, match, build_screen(match, error="Pick the players again."))
    try:
        services.select_squad(match, team_id, playing, by=request.user)
    except services.MatchServiceError as exc:
        params = {"edit_squad": team_id}
        return _render(request, match, build_screen(match, params, error=exc.message))
    match.refresh_from_db()
    return _render(request, match, build_screen(match))


@login_required
@require_POST
def toss(request, pk: int):
    match = _match_for_scorer(request, pk)
    try:
        winner = int(request.POST.get("winner", ""))
        services.start_match(
            match, toss_winner_id=winner, decision=request.POST.get("decision", ""), by=request.user
        )
    except ValueError:
        return _render(request, match, build_screen(match, error="Who won the toss?"))
    except services.MatchServiceError as exc:
        return _render(request, match, build_screen(match, error=exc.message))
    match.refresh_from_db()
    return _render(request, match, build_screen(match, message="Toss recorded. Play!"))


@login_required
@require_POST
def ball(request, pk: int):
    match = _match_for_scorer(request, pk)
    form = BallForm(request.POST)
    if not form.is_valid():
        return _render(
            request,
            match,
            build_screen(match, request.POST, error="That tap didn't register. Try again."),
        )
    event = form.to_event()
    names = player_names(match)
    params = request.POST

    if not form.cleaned_data.get("confirm") and match.status != Match.Status.SCHEDULED:
        before = match_state(match)
        try:
            after = apply(before, event)
        except ScoringError as exc:
            error = friendly_error(exc.code, exc.message, names, event)
            return _render(request, match, build_screen(match, params, error=error))
        if ends := ends_innings(before, after):
            # The innings this ball was bowled in (ending a match never opens a new one).
            ended = after.innings[len(before.innings) - 1]
            screen = build_screen(match, params)
            screen.stage = "confirm"
            screen.extra |= {
                "ends": ends,
                "post": [(k, v) for k, v in params.items() if k != "csrfmiddlewaretoken"],
                "after": ended,
                "last_mark": ended.deliveries[-1].mark if ended.deliveries else "",
                "team_names": screen.team_names,
            }
            return _render(request, match, screen)

    try:
        services.record_ball(
            match,
            event,
            ball_id=form.cleaned_data["ball_id"],
            expected_seq=form.cleaned_data["expected_seq"],
            by=request.user,
        )
    except services.SeqConflict:
        match.refresh_from_db()
        return _render(
            request,
            match,
            build_screen(match, error="Someone else scored a ball. The screen is up to date now."),
        )
    except services.MatchServiceError as exc:
        return _render(request, match, build_screen(match, params, error=exc.message))
    except ScoringError as exc:
        error = friendly_error(exc.code, exc.message, names, event)
        return _render(request, match, build_screen(match, params, error=error))
    match.refresh_from_db()
    return _render(request, match, build_screen(match))


@login_required
@require_POST
def undo(request, pk: int):
    match = _match_for_scorer(request, pk)
    last = match.balls.order_by("-seq").first()
    try:
        expected = int(request.POST.get("expected_seq", ""))
    except ValueError:
        expected = None
    try:
        services.undo_last_ball(match, by=request.user, expected_seq=expected)
    except services.MatchServiceError as exc:
        match.refresh_from_db()
        return _render(request, match, build_screen(match, error=exc.message))
    match.refresh_from_db()
    message = f"Undone: {last.mark or last.get_kind_display().lower()}" if last else ""
    return _render(request, match, build_screen(match, message=message))


@login_required
@require_POST
def bowl_out(request, pk: int):
    match = _match_for_scorer(request, pk)
    try:
        services.set_bowl_out_winner(match, int(request.POST.get("winner", "")), by=request.user)
    except (ValueError, services.MatchServiceError) as exc:
        message = getattr(exc, "message", "Pick the bowl-out winner.")
        return _render(request, match, build_screen(match, error=message))
    match.refresh_from_db()
    return _render(request, match, build_screen(match))
