"""Public match pages. Anyone can read them; nothing here writes.

Each view is wrapped in `condition(etag_func=...)`: the ETag is the match version, so a
browser (or an HTMX poll) that already has this version gets a bodiless 304 after one tiny
query. `no-cache` makes browsers ask every time instead of guessing from age.
"""

from __future__ import annotations

from django.core.cache import cache
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.template.loader import render_to_string
from django.views.decorators.cache import cache_control
from django.views.decorators.http import condition, require_GET

from .public import (
    announcement,
    is_live,
    live_screen,
    match_etag,
    release,
    scorecard,
    visible_matches,
)

LIVE_FRAGMENT_TTL = 60 * 10  # seconds; the key holds the version, so stale entries never show


def _etag(request, pk: int) -> str | None:
    return match_etag(pk)


def _match(pk: int):
    return get_object_or_404(visible_matches(), pk=pk)


def public_page(view):
    """GET only, ETag from the match version, and always revalidate."""
    return require_GET(cache_control(no_cache=True)(condition(etag_func=_etag)(view)))


def _live_context(match) -> dict:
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
def live(request, pk: int):
    match = _match(pk)
    return render(
        request,
        "spectator/live.html",
        {"match": match, "live_html": _live_fragment(match), "current": "live"},
    )


@public_page
def live_fragment(request, pk: int):
    return HttpResponse(_live_fragment(_match(pk)))


@public_page
def scorecard_page(request, pk: int):
    match = _match(pk)
    if match.rules_snapshot is None:
        raise Http404("The scorecard starts at the toss.")
    return render(
        request,
        "spectator/scorecard.html",
        {"match": match, "cards": scorecard(match), "current": "scorecard"},
    )


@public_page
def overs_page(request, pk: int):
    match = _match(pk)
    if match.rules_snapshot is None:
        raise Http404("Over by over starts at the toss.")
    return render(
        request,
        "spectator/overs.html",
        {"match": match, "cards": scorecard(match), "current": "overs"},
    )
