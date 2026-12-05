"""M3 acceptance: a whole 6-over match scored on a 375 px phone, one thumb, no keyboard.

The ball-by-ball script below was worked out by hand first:
  Velachery Vipers 55/4 (6 overs); Adyar Avengers 56/0 (1.4 overs).
"""

import re

import pytest
from playwright.sync_api import Page, expect

from matches.models import Match, ScorerAssignment
from matches.tests.factories import make_team, make_tournament, make_user, register

pytestmark = [pytest.mark.django_db(transaction=True)]

FIRST_INNINGS = [
    # over 1: 9 runs, 1 wicket (caught)
    "1", "4", "0", "wd", "2", "C", "1",
    # over 2: 14 runs, a no-ball and an undo
    "6", "nb1", "0", "1", "U", "2", "1", "0", "3",
    # over 3: 7 runs, bowled + run out (1 run completed)
    "W", "0", "1", "1", "4", "RO",
    # over 4: a maiden
    "0", "0", "0", "0", "0", "0",
    # over 5: 16 runs, 1 wicket
    "6", "6", "1", "2", "wd", "0", "W",
    # over 6: 9 runs
    "1", "1", "2", "4", "0", "1",
]  # fmt: skip
CHASE = ["6", "6", "6", "6", "6", "6", "6", "6", "6", "2"]


class Scorer:
    def __init__(self, page: Page):
        self.page = page

    def settle(self):
        """Wait for HTMX to finish swapping the panel."""
        self.page.wait_for_function("!document.querySelector('.htmx-request')")

    def click(self, locator):
        locator.click()
        self.settle()

    def get_ready(self):
        """Answer whatever the screen asks before a ball: confirm, new batter, bowler."""
        page = self.page
        for _ in range(4):
            confirm = page.get_by_role("button", name="Confirm", exact=True)
            if confirm.is_visible():
                self.click(confirm)
                continue
            pick = page.locator("form[hx-get] .row-btn").first
            if page.get_by_role("heading", name=re.compile(r"^(Who|New batter)")).is_visible():
                self.click(pick)
                continue
            return

    def key(self, label: str):
        self.click(self.page.get_by_role("button", name=label, exact=True))

    def chip(self, label: str):
        self.page.locator("label.chip", has_text=label).click()

    def wicket(self, how: str, *, fielder=False, runs: str | None = None):
        page = self.page
        page.get_by_role("button", name="Wicket", exact=True).click()
        sheet = page.locator("dialog#wicket")
        expect(sheet).to_be_visible()
        sheet.locator("label.row-btn", has_text=how).click()
        if runs is not None:
            sheet.locator(".when-run-out label.chip", has_text=runs).first.click()
        if fielder:
            sheet.locator(".when-fielder label.row-btn").first.click()
        self.click(sheet.get_by_role("button", name="Out", exact=True))

    def play(self, token: str):
        self.get_ready()
        match token:
            case "wd":
                self.chip("Wide")
                self.key("Dot ball")
            case "nb1":
                self.chip("No ball")
                self.key("1")
            case "U":
                self.key("Undo")
            case "W":
                self.wicket("Bowled")
            case "C":
                self.wicket("Caught", fielder=True)
            case "RO":
                self.wicket("Run out", fielder=True, runs="1")
            case "0":
                self.key("Dot ball")
            case "4":
                self.key("Four (boundary)")
            case "6":
                self.key("Six")
            case _:
                self.key(token)


def test_score_a_full_match_on_a_phone(page: Page, live_server, signed_in):
    tournament = make_tournament("Qlutch Cup")  # default rules: 6 overs, 7 a side
    vipers, avengers = make_team("Velachery Vipers", 7), make_team("Adyar Avengers", 7)
    for team, squad in (vipers, avengers):
        register(tournament, team, squad)
    match = Match.objects.create(
        tournament=tournament, team_a=vipers[0], team_b=avengers[0], number=1
    )
    scorer = make_user("scorer@qlutch.test")
    ScorerAssignment.objects.create(match=match, user=scorer)
    signed_in(scorer)

    page.goto(f"{live_server.url}/score/")
    s = Scorer(page)
    s.click(page.get_by_role("link", name=re.compile("Velachery Vipers")))

    # XIs: everyone is pre-ticked, so it is one tap per team.
    s.click(page.get_by_role("button", name="Confirm Velachery Vipers XI"))
    s.click(page.get_by_role("button", name="Confirm Adyar Avengers XI"))

    # Toss: Vipers win and bat.
    page.locator("label.row-btn", has_text="Velachery Vipers").click()
    page.locator("label.chip", has_text="Bat").click()
    s.click(page.get_by_role("button", name="Start match"))

    s.get_ready()  # openers and the first bowler
    assert_one_handed(page)

    for token in FIRST_INNINGS:
        s.play(token)
    s.get_ready()  # confirm the innings, then the chase's openers and bowler
    expect(page.get_by_text("Need 56")).to_be_visible()

    for token in CHASE:
        s.play(token)
    s.get_ready()  # confirm the match

    expect(page.get_by_role("heading", level=1)).to_have_text(
        "Adyar Avengers won by 6 wickets (26 balls left)"
    )

    match.refresh_from_db()
    first, second = match.innings.order_by("number")
    assert (first.summary.runs, first.summary.wickets, first.summary.legal_balls) == (55, 4, 36)
    assert (second.summary.runs, second.summary.wickets, second.summary.legal_balls) == (56, 0, 10)
    assert match.balls.count() == 39 + 10  # every tap stored exactly once; the undo removed one
    assert list(match.balls.values_list("seq", flat=True)) == list(range(49))
    assert match.status == Match.Status.COMPLETED


def assert_one_handed(page: Page):
    """Every scoring key is a big target in the bottom half of the screen."""
    height = page.viewport_size["height"]
    for label in ("Dot ball", "1", "2", "3", "Four (boundary)", "Six", "Wicket", "Undo"):
        box = page.get_by_role("button", name=label, exact=True).bounding_box()
        assert box["height"] >= 44, label
        assert box["y"] >= height * 0.5, f"{label} is out of thumb reach"
