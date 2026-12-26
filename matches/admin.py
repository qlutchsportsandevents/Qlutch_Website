from django.contrib import admin

from core.admin import ReadOnlyAdmin

from . import moderation
from .models import (
    Ball,
    BallEditLog,
    Match,
    MatchEvent,
    MatchReport,
    MatchSquad,
    ScorerAssignment,
)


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
    list_filter = ["status", "sport", "hidden", "tournament"]
    raw_id_fields = ["created_by"]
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
        "hidden",
        "share_code",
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


@admin.register(MatchEvent)
class MatchEventAdmin(ReadOnlyAdmin):
    list_display = ["match", "seq", "data", "scored_by", "server_recorded_at", "undone_at"]
    list_filter = ["match__sport"]


@admin.register(MatchReport)
class MatchReportAdmin(ReadOnlyAdmin):
    """What people have reported. Use the actions: hiding a match stops its link working."""

    list_display = ["match", "reason", "reported_by", "created_at", "handled"]
    list_filter = ["handled"]
    actions = ["hide_match", "leave_up"]

    @admin.action(description="Take the match down")
    def hide_match(self, request, queryset):
        for report in queryset.select_related("match"):
            moderation.hide(report.match, True, by=request.user)
        queryset.update(handled=True)

    @admin.action(description="Leave it up (or put it back)")
    def leave_up(self, request, queryset):
        for report in queryset.select_related("match"):
            moderation.hide(report.match, False, by=request.user)
        queryset.update(handled=True)
