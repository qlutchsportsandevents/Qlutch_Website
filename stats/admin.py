from django.contrib import admin

from core.admin import ReadOnlyAdmin

from .models import InningsSummary, PlayerMatchStats, TeamStanding


@admin.register(InningsSummary)
class InningsSummaryAdmin(ReadOnlyAdmin):
    list_display = ["innings", "runs", "wickets", "legal_balls"]


@admin.register(PlayerMatchStats)
class PlayerMatchStatsAdmin(ReadOnlyAdmin):
    list_display = ["player", "match", "runs", "balls", "wickets", "mvp_points"]
    list_filter = ["tournament"]
    search_fields = ["player__display_name"]


@admin.register(TeamStanding)
class TeamStandingAdmin(ReadOnlyAdmin):
    list_display = ["group", "position", "team", "played", "won", "lost", "points", "nrr"]
    list_filter = ["group__stage__tournament"]
