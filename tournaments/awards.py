"""Closing a tournament: computed awards, staff overrides, and tunable MVP weights.

Awards are computed from the leaderboards (`stats/leaderboards.py`), so the rules for who
wins match what the public boards show. An override is the staff's call and survives a
re-close; clearing it puts the computed winner back.
"""

from __future__ import annotations

from django.db import transaction

from accounts.models import PlayerProfile
from core.models import audit
from matches.engine_io import match_state
from matches.models import Match
from scoring.mvp import MvpWeights
from stats.leaderboards import Totals, ranked, tournament_totals
from stats.services import rebuild_match_stats

from .models import Award, Tournament
from .services import TournamentServiceError

NEEDS_REASON = "needs_reason"
NOT_IN_TOURNAMENT = "not_in_tournament"
NO_STATS = "no_stats"

Kind = Award.Kind

# Which leaderboard decides each award, and how its winning figure is described.
AWARD_BOARDS: dict[str, tuple[str, str]] = {
    Kind.PLAYER_OF_TOURNAMENT: ("mvp", "{t.mvp} MVP pts"),
    Kind.TOP_BATTER: ("runs", "{t.runs} runs"),
    Kind.TOP_BOWLER: ("wickets", "{t.wickets} wickets"),
    Kind.BEST_FIELDER: ("fielding", "{t.dismissals} dismissals"),
}


def compute_awards(tournament: Tournament) -> dict[str, Totals]:
    """The computed winner of each award (kinds with no qualifying player are left out)."""
    totals = tournament_totals(tournament)
    winners = {}
    for kind, (board, _) in AWARD_BOARDS.items():
        if top := ranked(tournament, board, totals):
            winners[kind] = top[0]
    return winners


def _value(kind: str, t: Totals) -> str:
    return AWARD_BOARDS[kind][1].format(t=t)[:60]


@transaction.atomic
def close_tournament(tournament: Tournament, *, by) -> list[Award]:
    """Mark the tournament completed and (re)compute its awards. Overrides are kept."""
    if not tournament.is_cricket:
        if not tournament.matches.filter(status=Match.Status.COMPLETED).exists():
            raise TournamentServiceError(NO_STATS, "No match has been finished yet.")
    elif not tournament.player_stats.exists():
        raise TournamentServiceError(NO_STATS, "No match has been scored yet, so no awards.")
    winners = compute_awards(tournament)
    kept = set(tournament.awards.filter(is_override=True).values_list("kind", flat=True))
    tournament.awards.exclude(kind__in=kept).delete()
    for kind, t in winners.items():
        if kind not in kept:
            Award.objects.create(
                tournament=tournament,
                kind=kind,
                player_id=t.player,
                computed_value=_value(kind, t),
                awarded_by=by,
            )
    before = tournament.status
    tournament.status = Tournament.Status.COMPLETED
    tournament.save(update_fields=["status", "updated_at"])
    audit(
        by,
        "close_tournament",
        tournament,
        before={"status": before},
        after={"awards": {k: t.player for k, t in winners.items()}, "kept": sorted(kept)},
    )
    return list(tournament.awards.order_by("kind"))


def tournament_players(tournament: Tournament):
    """Players who appear in this tournament's stats: the only ones who can win an award."""
    ids = tournament.player_stats.values_list("player_id", flat=True)
    return PlayerProfile.objects.filter(pk__in=ids).order_by("display_name")


@transaction.atomic
def override_award(
    tournament: Tournament, kind: str, player: PlayerProfile, reason: str, *, by
) -> Award:
    reason = reason.strip()
    if kind not in Kind.values:
        raise ValueError(kind)
    if not reason:
        raise TournamentServiceError(NEEDS_REASON, "Say why you're overriding the award.")
    if not tournament_players(tournament).filter(pk=player.pk).exists():
        raise TournamentServiceError(
            NOT_IN_TOURNAMENT, f"{player.display_name} hasn't played in this tournament."
        )
    award = tournament.awards.filter(kind=kind).first()
    before = {"player": award.player_id, "override": award.is_override} if award else None
    award = award or Award(tournament=tournament, kind=kind)
    award.player = player
    award.is_override = True
    award.override_reason = reason
    award.awarded_by = by
    award.save()
    audit(by, "override_award", award, before=before, after={"player": player.pk}, note=reason)
    return award


@transaction.atomic
def clear_override(tournament: Tournament, kind: str, *, by) -> Award | None:
    """Drop the override and put the computed winner back."""
    award = tournament.awards.filter(kind=kind, is_override=True).first()
    if award is None:
        return None
    before = {"player": award.player_id, "reason": award.override_reason}
    winner = compute_awards(tournament).get(kind)
    if winner is None:
        audit(by, "clear_award_override", award, before=before)
        award.delete()
        return None
    award.player_id = winner.player
    award.computed_value = _value(kind, winner)
    award.is_override = False
    award.override_reason = ""
    award.awarded_by = by
    award.save()
    audit(by, "clear_award_override", award, before=before, after={"player": winner.player})
    return award


@transaction.atomic
def set_mvp_weights(tournament: Tournament, weights: MvpWeights, *, by) -> int:
    """Save new MVP weights and re-score every match already played. Returns that count."""
    rules = tournament.rules_or_default
    before = rules.mvp_weights
    rules.tournament = tournament
    rules.mvp_weights = weights.to_dict()
    rules.save()
    tournament.rules = rules
    played = list(tournament.matches.filter(rules_snapshot__isnull=False))
    for match in played:
        match.tournament = tournament  # so the rebuild sees the new weights
        rebuild_match_stats(match, match_state(match))
    audit(by, "set_mvp_weights", tournament, before=before, after=rules.mvp_weights)
    return len(played)
