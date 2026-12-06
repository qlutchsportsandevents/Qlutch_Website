"""M8 acceptance: the signal drops mid-over, the scorer carries on, reloads the page with
no signal, and every ball reaches the server exactly once, in order, when it comes back.
"""

import pytest
from playwright.sync_api import Page, expect

from matches.models import Match, ScorerAssignment
from matches.tests.factories import (
    make_match,
    make_team,
    make_tournament,
    make_user,
    register,
    start,
)

from .test_score_full_match import Scorer

pytestmark = [pytest.mark.django_db(transaction=True)]

ONLINE = ["1", "2"]
# Eight balls without a signal: a wide, a wicket (then a new batter and, the over being
# done, a new bowler), and a ball undone before it was ever sent.
OFFLINE = ["1", "4", "0", "wd", "W", "2", "U", "6", "1", "0"]
MARKS = ["1", "2", "1", "4", "0", "1wd", "W", "6", "1", "0"]


class OfflineScorer(Scorer):
    def settle(self):
        """Offline taps are drawn at once by JS; online ones wait for HTMX."""
        self.page.wait_for_function("!document.querySelector('.htmx-request')")

    def get_ready(self):
        """Pick the first name offered when the screen asks for a batter or bowler."""
        page = self.page
        for _ in range(4):
            heading = page.locator("h2", has_text="Who").or_(
                page.locator("h2", has_text="New batter")
            )
            if heading.first.is_visible():
                self.click(page.locator(".row-btn").first)
                continue
            return


def waiting(page: Page) -> int:
    return page.evaluate("window.QlutchOffline ? window.QlutchOffline.waiting() : -1")


def test_offline_mid_over_then_sync(page: Page, context, live_server, signed_in):
    tournament = make_tournament("Rain Cup", overs_per_innings=3, players_per_side=5)
    vipers, avengers = make_team("Vipers", 5), make_team("Avengers", 5)
    for team, squad in (vipers, avengers):
        register(tournament, team, squad)
    match = make_match(vipers, avengers, tournament=tournament)
    match = start(match, match.team_a)
    scorer = make_user("scorer@qlutch.test")
    ScorerAssignment.objects.create(match=match, user=scorer)
    signed_in(scorer)

    page.goto(f"{live_server.url}/score/{match.pk}/")
    s = OfflineScorer(page)
    for token in ONLINE:
        s.play(token)
    assert match.balls.count() == 2

    # The service worker has to be in charge before the signal goes.
    page.wait_for_function("navigator.serviceWorker.controller !== null", timeout=10_000)

    context.set_offline(True)
    expect(page.locator("[data-local-panel]")).to_be_visible()
    expect(page.locator(".sync-bar")).to_contain_text("No signal")

    for token in OFFLINE:
        s.play(token)
    expect(page.locator("[data-local-score]")).to_have_text("16/1")
    page.evaluate("QlutchOffline.flushed()")  # the last tap is written to IndexedDB
    assert waiting(page) == 8
    assert match.balls.count() == 2  # nothing has reached the server

    # A reload with no signal: the page comes from the phone, the balls from IndexedDB.
    response = page.reload()
    assert response.from_service_worker
    expect(page.locator("[data-local-panel]")).to_be_visible()
    expect(page.locator("[data-local-score]")).to_have_text("16/1")
    expect(page.locator(".sync-bar")).to_contain_text("8 saved on this phone")
    # The page was the phone's saved copy (from before any ball), not a fresh one.
    assert '"seq": 0,' in response.text()

    context.set_offline(False)
    page.wait_for_function(
        "window.QlutchOffline && QlutchOffline.waiting() === 0 && !QlutchOffline.isLocal()",
        timeout=15_000,
    )
    expect(page.locator("#ballform")).to_be_visible()  # the server's own panel again

    balls = list(match.balls.order_by("seq"))
    assert [b.seq for b in balls] == list(range(10))
    assert len({b.pk for b in balls}) == 10
    assert [b.mark for b in balls] == MARKS
    match.refresh_from_db()
    inn = match.innings.get(number=1)
    assert (inn.summary.runs, inn.summary.wickets) == (16, 1)
    assert match.status == Match.Status.LIVE
