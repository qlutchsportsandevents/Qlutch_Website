"""Public match pages. Anyone can read them; nothing here writes.

Each view is wrapped in `condition(etag_func=...)`: the ETag is the match version, so a
browser (or an HTMX poll) that already has this version gets a bodiless 304 after one tiny
query. `no-cache` makes browsers ask every time instead of guessing from age.
"""

from __future__ import annotations

from django.contrib import messages
from django.core.cache import cache
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.decorators.cache import cache_control, never_cache
from django.views.decorators.http import condition, require_GET

from . import moderation, sport_public
from .forms import ReportForm
from .public import (
    announcement,
    is_live,
    live_screen,
    match_etag,
    release,
    scorecard,
    shared_matches,
    visible_matches,
)
from .sport_public import sport_screen

LIVE_FRAGMENT_TTL = 60 * 10  # seconds; the key holds the version, so stale entries never show


def _which(pk: int | None = None, code: str | None = None) -> dict:
    """The URLs carry a match number (public) or a code (quick)."""
    return {"pk": pk} if code is None else {"share_code": code}


def _etag(request, **kwargs) -> str | None:
    return match_etag(**_which(**kwargs))


def _match(**kwargs):
    which = _which(**kwargs)
    matches = shared_matches() if "share_code" in which else visible_matches()
    return get_object_or_404(matches, **which)


def public_page(view):
    """GET only, ETag from the match version, and always revalidate."""
    return require_GET(cache_control(no_cache=True)(condition(etag_func=_etag)(view)))


def _live_context(match) -> dict:
    if not match.is_cricket:
        s = sport_screen(match)
        polling = s.stage == "live"
        said = sport_public.announcement(s)
        return {"s": s, "match": match, "polling": polling, "announce": said}
    s = live_screen(match)
    return {"s": s, "match": match, "polling": is_live(match), "announce": announcement(s)}


def _live_fragment(match) -> str:
    """The polled fragment, rendered once per match version per process."""
    key = f"public:live:{match.pk}:{match.version}:{release()}"
    html = cache.get(key)
    if html is None:
        html = render_to_string("spectator/_live.html", _live_context(match))
        cache.set(key, html, LIVE_FRAGMENT_TTL)
    return html


@public_page
def live(request, **kwargs):
    match = _match(**kwargs)
    return render(
        request,
        "spectator/live.html",
        {"match": match, "live_html": _live_fragment(match), "current": "live"},
    )


@public_page
def live_fragment(request, **kwargs):
    return HttpResponse(_live_fragment(_match(**kwargs)))


@public_page
def scorecard_page(request, **kwargs):
    match = _match(**kwargs)
    if match.rules_snapshot is None or not match.is_cricket:
        raise Http404("The scorecard starts at the toss.")
    return render(
        request,
        "spectator/scorecard.html",
        {"match": match, "cards": scorecard(match), "current": "scorecard"},
    )


@public_page
def overs_page(request, **kwargs):
    match = _match(**kwargs)
    if match.rules_snapshot is None or not match.is_cricket:
        raise Http404("Over by over starts at the toss.")
    return render(
        request,
        "spectator/overs.html",
        {"match": match, "cards": scorecard(match), "current": "overs"},
    )


@never_cache
def report(request, code: str):
    """Tell Qlutch about a quick match with something wrong in it. No account needed."""
    match = _match(code=code)
    form = ReportForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        reporter = request.user if request.user.is_authenticated else None
        moderation.report_match(match, form.cleaned_data["reason"], by=reporter)
        messages.success(request, "Thank you. We'll look at it.")
        return redirect("shared:match", code=code)
    return render(request, "spectator/report.html", {"match": match, "form": form})
