"""Tournaments over JSON, for anyone to read. The same things the website's pages show.

GET /api/v1/tournaments/          Qlutch's own, newest first
GET /api/v1/tournaments/<slug>/   one tournament: its matches by stage, and its tables

Other organisers' tournaments aren't listed, as on the website, but open for anyone who has
the link.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from rest_framework.response import Response
from rest_framework.views import APIView

from matches.models import Match
from tournaments.models import Tournament
from tournaments.tables import TableRow, points_tables
from tournaments.views import fixtures_by_stage

LISTED = 30

#: The figure that splits teams level on points: short heading, what it means, how to read it.
Figure = tuple[str, str, Callable[[TableRow], str]]
DECIDERS: dict[str, Figure] = {
    "cricket": ("NRR", "Net run rate", lambda r: r.nrr_text),
    "football": ("GD", "Goal difference", lambda r: r.score_text),
    "volleyball": ("Sets", "Sets won less lost", lambda r: r.sets_text),
}
GAMES: Figure = ("Games", "Games won less lost", lambda r: r.sets_text)


def _card(t: Tournament) -> dict[str, Any]:
    return {
        "slug": t.slug,
        "name": t.name,
        "sport": t.sport,
        "status": t.status,
        "status_text": t.get_status_display(),
        "venue": t.venue,
        "starts_on": t.starts_on,
        "url": reverse("tournaments:overview", args=[t.slug]),
    }


def _match(match: Match) -> dict[str, Any]:
    known = bool(match.team_a_id and match.team_b_id)
    winner = {match.team_a_id: "a", match.team_b_id: "b"}.get(match.winner_id)
    return {
        "id": match.pk,
        "number": match.number,
        "code": match.code,
        # A place still to be filled reads "Winner SF1", and isn't a team yet.
        "a": match.team_a.name if match.team_a else match.team_a_source or "To be decided",
        "b": match.team_b.name if match.team_b else match.team_b_source or "To be decided",
        "decided": {"a": match.team_a_id is not None, "b": match.team_b_id is not None},
        "live": match.status in (Match.Status.LIVE, Match.Status.INNINGS_BREAK),
        "winner": winner if match.winner_id else None,
        "result_text": match.result_text,
        "scheduled_at": match.scheduled_at,
        "group": match.group.name if match.group and match.group.name != "League" else "",
        "url": reverse("public:live", args=[match.pk]) if known and not match.hidden else None,
    }


def _row(row: TableRow, sport: str, figure: Callable[[TableRow], str]) -> dict[str, Any]:
    level = "drawn" if sport == "football" else "tied"
    rare = ((row.tied, level), (row.no_result, "no result"))
    record = [f"{row.won} won", *(f"{n} {word}" for n, word in rare if n), f"{row.lost} lost"]
    return {
        "position": row.position,
        "team": row.team,
        "qualifies": row.qualifies,
        "played": row.played,
        "record": ", ".join(record),
        "decider": figure(row),
        "points": row.points,
    }


class Tournaments(APIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request):
        shown = Tournament.objects.filter(is_public=True, organiser=None).exclude(
            status=Tournament.Status.DRAFT
        )
        return Response({"tournaments": [_card(t) for t in shown[:LISTED]]})


class TournamentDetail(APIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request, slug: str):
        t = get_object_or_404(Tournament.objects.select_related("organiser"), slug=slug)
        if not t.is_open_to_all:
            raise Http404
        short, name, figure = DECIDERS.get(t.sport, GAMES)
        return Response(
            _card(t)
            | {
                "run_by": t.run_by,
                "takes_entries": t.takes_entries,
                "has_leaders": t.has_leaders,
                "stages": [
                    {"name": stage.name if stage else "", "matches": [_match(m) for m in rows]}
                    for stage, rows in fixtures_by_stage(t)
                ],
                "decider": {"short": short, "name": name},
                "tables": [
                    {
                        "name": table.name,
                        "qualifiers": table.qualifiers,
                        "rows": [_row(r, t.sport, figure) for r in table.rows],
                    }
                    for table in points_tables(t)
                ],
            }
        )
