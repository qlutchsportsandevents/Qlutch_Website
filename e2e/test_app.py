"""The phone app, end to end: one match in every sport, half of it without a signal.

This is the app's web build in a phone-sized Chromium, talking to a real Django server. It has
the same screens, engines and syncing as the Android app; only what belongs to the phone itself
(storage, vibration, the share sheet) differs. Build it first, in `mobile/`: `npm run e2e:build`.
"""

from __future__ import annotations

import json
import mimetypes
import os
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from rest_framework_simplejwt.tokens import RefreshToken

from api.views import user_json
from matches.models import Match
from matches.sync import log_json
from matches.tests.factories import make_user

pytestmark = [pytest.mark.django_db(transaction=True)]

BUILD = Path(__file__).parent.parent / "mobile" / "dist" / "web"
APP = "http://qlutch.localhost"  # what e2e:build tells the app its server is called


class Phone:
    def __init__(self, page: Page, server: str, user):
        self.page, self.server, self.signal = page, server, True
        self.errors: list[str] = []
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        page.route(f"{APP}/**", self._answer)
        page.goto(APP)
        refresh = RefreshToken.for_user(user)
        session = {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": user_json(user),
        }
        page.evaluate("s => localStorage.setItem('session', s)", json.dumps(session))

    def _answer(self, route) -> None:
        """The app's own files are always there, as on a phone. The server needs a signal."""
        path = route.request.url.removeprefix(APP).split("?")[0]
        if path.startswith("/api/"):
            if not self.signal:
                return route.abort("internetdisconnected")
            url = route.request.url.replace(APP, self.server)
            return route.fulfill(response=route.fetch(url=url))
        file = BUILD / path.lstrip("/")
        if not file.is_file():
            file = BUILD / "index.html"  # the app finds its own way to the screen
        kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        return route.fulfill(body=file.read_bytes(), content_type=kind)

    def tap(self, name, exact: bool = True) -> None:
        self.page.get_by_role("button", name=name, exact=exact).first.click()

    def sees(self, name) -> bool:
        return self.page.get_by_role("button", name=name).first.is_visible()

    def saved(self) -> dict:
        """The match as this phone has it."""
        key = "match:" + self.page.url.split("/")[-1]
        return json.loads(self.page.evaluate("k => localStorage[k]", key))

    def wait_until_sent(self) -> None:
        self.page.wait_for_function(
            "k => { const m = JSON.parse(localStorage[k]);"
            " return m.server_id && m.synced.length === m.events.length && !m.problem; }",
            arg="match:" + self.page.url.split("/")[-1],
        )


@pytest.fixture
def phone(page, live_server):
    if not (BUILD / "index.html").exists():
        if os.environ.get("CI"):
            pytest.fail("The app wasn't built.")
        pytest.skip("Build the app first: cd mobile && npm run e2e:build")
    return Phone(page, live_server.url, make_user("scorer@example.com"))


def rally(phone: Phone, points: str) -> None:
    for side in points:
        if phone.sees("Change ends") or phone.sees("Carry on without swapping"):
            phone.tap("Carry on without swapping")
        phone.tap(f"Rally to {'Mongoose' if side == 'a' else 'Cobras'}", exact=False)


def bat(phone: Phone, balls: list[str]) -> None:
    for ball in balls:
        # New batters and bowlers: take the first name offered.
        for _ in range(3):
            if phone.sees("Dot ball"):
                break
            phone.page.get_by_role("button", name="Player").first.click()
            phone.page.wait_for_timeout(50)
        phone.tap(ball)


def goal(phone: Phone, side: int) -> None:
    phone.page.get_by_role("button", name="Goal", exact=True).nth(side).click()
    phone.tap("Save goal")


# Each sport: how it opens, what is scored with a signal, what is scored without one, and the
# result on the screen and on the server, all worked out by hand.
GAMES = {
    "badminton": (
        lambda p: p.tap("Mongoose serve first"),
        lambda p: rally(p, "b" * 5 + "a" * 21),
        lambda p: rally(p, "b" * 3 + "a" * 21),
        "21-5, 21-3",
        "Mongoose won 2-0",
    ),
    "pickleball": (
        lambda p: p.tap("Cobras serve first"),
        # Doubles, one game to 11, and only the servers score. The first side to serve has one
        # turn; after that both partners get one before the serve goes over.
        lambda p: rally(p, "a" + "a" * 4 + "bb" + "b" * 2),
        lambda p: rally(p, "aa" + "a" * 7),
        "11-2",
        "Mongoose won 11-2",
    ),
    "volleyball": (
        lambda p: p.tap("Mongoose serve first"),
        lambda p: rally(p, "b" * 25 + "a" * 10),
        lambda p: rally(p, "a" * 15 + "b" * 4 + "a" * 15),
        "0-25, 25-0, 15-4",
        "Mongoose won 2-1",
    ),
    "football": (
        lambda p: p.tap("Kick off"),
        lambda p: (goal(p, 0), goal(p, 1), p.tap("End first half", exact=False)),
        lambda p: (p.tap("Start second half"), goal(p, 0), p.tap("End second half", exact=False)),
        "Mongoose won 2-1",
        "Mongoose won 2-1",
    ),
    "cricket": (
        lambda p: None,
        lambda p: bat(p, ["6, boundary", "1 run", "Dot ball", "4, boundary", "2 runs", "1 run"]),
        lambda p: bat(p, ["6, boundary", "6, boundary", "1 run", "4, boundary"]),
        "Cobras won by 2 wickets",
        "Cobras won by 2 wickets (2 balls left)",
    ),
}


RULES = {
    "cricket": '{"overs_per_innings": 1, "size": 3}',
    "pickleball": '{"best_of": 1, "doubles": true}',
}


@pytest.mark.parametrize("sport", GAMES)
def test_a_match_half_without_a_signal(phone: Phone, sport: str):
    begin, first, second, shown, result = GAMES[sport]
    page = phone.page
    if rules := RULES.get(sport):  # remembered from last time, as the app does
        page.evaluate("([k, v]) => localStorage.setItem(k, v)", [f"last:{sport}", rules])
    page.goto(f"{APP}/new/{sport}")
    page.get_by_role("textbox").nth(0).fill("Mongoose")
    page.get_by_role("textbox").nth(1).fill("Cobras")
    if sport == "cricket":
        page.get_by_role("radio", name="Mongoose").click()
        page.get_by_role("radio", name="Bat", exact=True).click()
    phone.tap("Start")
    phone.tap("Share")
    phone.tap("Put it online")
    expect(page.get_by_role("button", name="Send the link")).to_be_visible()
    page.keyboard.press("Escape")

    begin(phone)
    first(phone)
    phone.wait_until_sent()
    phone.signal = False
    second(phone)
    phone.tap("Undo")
    expect(page.get_by_text(shown)).to_have_count(0)
    page.reload()  # closed and opened again, still without a signal
    expect(page.get_by_role("button", name="Undo")).to_be_visible()
    last = {
        "football": lambda: phone.tap("End second half", exact=False),
        "cricket": lambda: bat(phone, ["4, boundary"]),
    }.get(sport, lambda: rally(phone, "a"))
    last()
    expect(page.get_by_text(shown).first).to_be_visible()

    match = Match.objects.get()
    assert match.status != Match.Status.COMPLETED  # the server hasn't heard the end yet
    phone.signal = True
    page.reload()
    phone.wait_until_sent()
    match.refresh_from_db()
    assert match.status == Match.Status.COMPLETED
    assert match.result_text == result
    assert [e["id"] for e in log_json(match)] == [e["id"] for e in phone.saved()["events"]]
    assert phone.errors == []


def test_a_rude_name_can_be_put_right(phone: Phone):
    page = phone.page
    page.goto(f"{APP}/new/badminton")
    page.get_by_role("textbox").nth(0).fill("Shit FC")
    phone.tap("Start")
    phone.tap("Share")
    phone.tap("Put it online")
    expect(page.get_by_text("Not going online")).to_be_attached()
    assert not Match.objects.exists()

    page.reload()
    phone.tap("Match options")
    phone.tap("Change names")
    page.get_by_role("textbox").nth(0).fill("Mongoose")
    phone.tap("Save")
    phone.wait_until_sent()
    page.wait_for_function("() => !document.body.innerText.includes('Not going online')")
    assert Match.objects.get().team_a.name == "Mongoose"
    assert phone.errors == []
