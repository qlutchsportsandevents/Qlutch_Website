"""Public match pages: who can see them, polling with ETag/304, and that every number on
the scorecard and over-by-over pages is the engine's."""

from __future__ import annotations

import pytest
from django.core.cache import cache
from django.urls import reverse

from matches import public
from matches.engine_io import match_state
from matches.models import Match
from matches.public import announcement, live_screen, release, scorecard
from scoring import Extra, WicketType
from scoring.scorecard import dismissal_text, overs_text

from .factories import Scorer, make_match, make_team, make_tournament, register, start

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()


@pytest.fixture
def teams():
    return make_team("Vipers", players=4), make_team("Avengers", players=4)


@pytest.fixture
def tournament(teams):
    t = make_tournament(overs_per_innings=2, players_per_side=4)
    for team, squad in teams:
        register(t, team, squad)
    return t


@pytest.fixture
def match(tournament, teams):
    return make_match(*teams, tournament=tournament, number=7)


@pytest.fixture
def played(match, teams):
    """First innings done (with every kind of mark), second innings under way."""
    start(match, teams[0][0])
    s = Scorer(match)
    s.ball(1)
    s.four()
    s.wide()
    s.ball(0, extra=Extra.BYE, extra_runs=2)
    s.out(WicketType.CAUGHT, fielders=(teams[1][1][2].pk,))
    s.six()
    s.ball(1, extra=Extra.NO_BALL)
    s.dots(1)
    s.out(WicketType.BOWLED)
    s.dots(5)  # end of the first innings: 2 overs
    s.ball(1)
    s.four()
    match.refresh_from_db()
    return match


def url(name, match):
    return reverse(f"public:{name}", args=[match.pk])


class TestWhoCanSee:
    def test_anyone_can_read_every_page(self, client, played):
        for name in ("live", "live_fragment", "scorecard", "overs"):
            assert client.get(url(name, played)).status_code == 200

    def test_private_tournaments_are_hidden(self, client, played, tournament):
        tournament.is_public = False
        tournament.save()
        for name in ("live", "live_fragment", "scorecard", "overs"):
            assert client.get(url(name, played)).status_code == 404

    def test_get_only(self, client, played):
        assert client.post(url("live", played)).status_code == 405

    def test_before_the_toss(self, client, match):
        response = client.get(url("live", match))
        assert "Not started" in response.content.decode()
        assert client.get(url("scorecard", match)).status_code == 404
        assert client.get(url("overs", match)).status_code == 404

    def test_no_private_details_and_no_cookies(self, client, played, teams):
        response = client.get(url("scorecard", played))
        html = response.content.decode()
        for _, squad in teams:
            for p in squad:
                assert p.user.email not in html
        assert "csrfmiddlewaretoken" not in html
        assert "X-CSRFToken" not in html
        assert not response.cookies
        assert "Cookie" not in response.get("Vary", "")


class TestPolling:
    def test_unchanged_match_answers_304(self, client, played):
        first = client.get(url("live_fragment", played))
        etag = first["ETag"]
        assert etag == f'"m{played.pk}-v{played.version}-{release()}"'
        assert first["Cache-Control"] == "no-cache"

        again = client.get(url("live_fragment", played), headers={"if-none-match": etag})
        assert again.status_code == 304
        assert again.content == b""

    def test_a_new_release_changes_the_etag(self, client, played, monkeypatch):
        etag = client.get(url("live_fragment", played))["ETag"]
        monkeypatch.setattr(public, "release", lambda: "newbuild")
        response = client.get(url("live_fragment", played), headers={"if-none-match": etag})
        assert response.status_code == 200  # never old markup with the new deploy's CSS

    def test_a_new_ball_changes_the_etag(self, client, played):
        etag = client.get(url("live_fragment", played))["ETag"]
        Scorer(played).six()
        response = client.get(url("live_fragment", played), headers={"if-none-match": etag})
        assert response.status_code == 200
        assert response["ETag"] != etag
        assert "data-version" in response.content.decode()

    def test_polls_while_live_and_stops_at_the_result(self, client, played):
        assert "hx-trigger" in client.get(url("live_fragment", played)).content.decode()
        s = Scorer(played)
        while not s.state.finished:
            s.six()
        html = client.get(url("live_fragment", played)).content.decode()
        assert "hx-trigger" not in html
        played.refresh_from_db()
        assert played.result_text in html

    def test_the_live_page_shows_the_crease(self, client, played):
        state = match_state(played)
        inn = state.current
        s = live_screen(played)
        assert s.stage == "live"
        assert (s.crease.striker, s.crease.non_striker) == (inn.striker, inn.non_striker)
        html = client.get(url("live", played)).content.decode()
        assert s.name(inn.striker) in html
        assert f"Need {inn.runs_needed}" in html
        assert announcement(s).startswith(f"Avengers {inn.runs} for {inn.wickets} after")
        assert f"Need {inn.runs_needed} off {inn.balls_remaining} balls." in announcement(s)


class TestScorecardIsTheEngines:
    def test_every_line_matches_the_engine(self, played):
        state = match_state(played)
        cards = scorecard(played)
        assert [c.number for c in cards] == [i.number for i in state.innings]
        bpo = state.rules.balls_per_over
        for card, inn in zip(cards, state.innings, strict=True):
            assert card.score == f"{inn.runs}/{inn.wickets}"
            assert card.overs == overs_text(inn.legal_balls, bpo)
            assert card.extras_total == inn.extras.total
            batters = sorted(inn.batters.values(), key=lambda b: b.position)
            assert [(r.runs, r.balls, r.fours, r.sixes) for r in card.batting] == [
                (b.runs, b.balls, b.fours, b.sixes) for b in batters
            ]
            assert len(card.batting) + len(card.did_not_bat) == len(inn.batting_lineup)
            assert [(r.runs, r.wickets, r.maidens, r.wides, r.no_balls) for r in card.bowling] == [
                (b.runs, b.wickets, b.maidens, b.wides, b.no_balls) for b in inn.bowlers.values()
            ]
            assert [f["score"] for f in card.fall_of_wickets] == [
                f"{f.number}-{f.runs}" for f in inn.fall_of_wickets
            ]
            assert sum(p["runs"] for p in card.partnerships) == sum(
                p.runs for p in inn.partnerships
            )
            assert [(o.runs, o.wickets, len(o.cells)) for o in card.overs_list] == [
                (o.runs, o.wickets, len(o.marks)) for o in inn.overs
            ]

    def test_the_first_innings_in_detail(self, played, teams):
        card = scorecard(played)[0]
        assert card.score == "16/2"
        assert card.extras_total == 4
        assert card.extras_detail == "wd 1, nb 1, b 2"
        fielder = teams[1][1][2].display_name
        # The single rotates the strike, so the other opener is caught; the new batter is
        # bowled in over 2.
        assert [b.dismissal for b in card.batting] == [
            "not out",
            f"c {fielder} b Avengers 1",
            "b Avengers 2",
            "not out",
        ]
        assert [f["score"] for f in card.fall_of_wickets] == ["1-8", "2-16"]
        assert [c.mark for c in card.overs_list[0].cells] == [
            "1",
            "4",
            "1wd",
            "2b",
            "W",
            "6",
            "nb1",
            "·",
        ]
        assert [c.tone for c in card.overs_list[0].cells][:5] == [
            "run",
            "boundary",
            "extra",
            "extra",
            "wicket",
        ]

    def test_pages_render_the_cards(self, client, played):
        state = match_state(played)
        inn = state.innings[0]
        names = live_screen(played).names
        html = client.get(url("scorecard", played)).content.decode()
        for b in inn.batters.values():
            assert dismissal_text(b, names.__getitem__) in html
        assert "Fall of wickets" in html
        assert "Partnerships" in html
        assert 'aria-current="page"' in html

        html = client.get(url("overs", played)).content.decode()
        assert "Over 1" in html
        assert "Over 2" in html
        assert "sector-boundary" in html
        assert "sector-wicket" in html


class TestHome:
    def test_lists_live_upcoming_and_results(self, client, played, teams, tournament):
        upcoming = make_match(*teams, tournament=tournament, number=8)
        done = make_match(*teams, tournament=tournament, number=9)
        Match.objects.filter(pk=done.pk).update(status=Match.Status.COMPLETED, result_text="Done!")
        html = client.get(reverse("core:home")).content.decode()
        for m in (played, upcoming, done):
            assert url("live", m) in html
        assert "Done!" in html
