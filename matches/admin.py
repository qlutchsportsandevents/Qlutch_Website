from django.contrib import admin

from core.admin import ReadOnlyAdmin

from .models import Ball, BallEditLog, Match, MatchSquad, ScorerAssignment


class SquadInline(admin.TabularInline):
    model = MatchSquad
    extra = 0
    raw_id_fields = ["player"]


class ScorerInline(admin.TabularInline):
    model = ScorerAssignment
    fk_name = "match"
    extra = 0
    raw_id_fields = ["user", "assigned_by"]


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    """Fixture details only. The toss, results and balls change through the match
    services (the staff tools), which keep the derived data in step."""

    list_display = ["__str__", "tournament", "scheduled_at", "status", "result_text"]
    list_filter = ["status", "tournament"]
    search_fields = ["team_a__name", "team_b__name", "code"]
    inlines = [SquadInline, ScorerInline]
    readonly_fields = [
        "status",
        "toss_winner",
        "toss_decision",
        "rules_snapshot",
        "result_type",
        "winner",
        "decided_by",
        "result_text",
        "bowl_out_winner",
        "version",
    ]


@admin.register(Ball)
class BallAdmin(ReadOnlyAdmin):
    list_display = ["match", "seq", "innings_number", "over_number", "mark", "edited"]
    list_filter = ["match__tournament"]
    ordering = ["match", "seq"]


@admin.register(BallEditLog)
class BallEditLogAdmin(ReadOnlyAdmin):
    list_display = ["created_at", "match", "seq", "action", "editor", "reason"]
    list_filter = ["action"]
