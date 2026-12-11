from django.contrib import admin

from .models import (
    Award,
    Group,
    GroupTeam,
    Registration,
    Stage,
    Tournament,
    TournamentRules,
    TournamentScorer,
)


class RulesInline(admin.StackedInline):
    model = TournamentRules
    can_delete = False


class StageInline(admin.TabularInline):
    model = Stage
    extra = 0


class TournamentScorerInline(admin.TabularInline):
    model = TournamentScorer
    fk_name = "tournament"
    extra = 0
    raw_id_fields = ["user", "assigned_by"]


@admin.register(Tournament)
class TournamentAdmin(admin.ModelAdmin):
    list_display = ["name", "status", "format", "starts_on", "venue"]
    list_filter = ["status", "format"]
    search_fields = ["name", "venue"]
    inlines = [RulesInline, StageInline, TournamentScorerInline]


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ["team", "tournament", "status", "payment_status", "paid_at"]
    list_filter = ["tournament", "status", "payment_status"]
    filter_horizontal = ["squad"]


class GroupTeamInline(admin.TabularInline):
    model = GroupTeam
    extra = 0


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ["__str__", "stage"]
    list_filter = ["stage__tournament"]
    inlines = [GroupTeamInline]


@admin.register(Award)
class AwardAdmin(admin.ModelAdmin):
    list_display = ["tournament", "kind", "player", "is_override"]
    list_filter = ["tournament", "kind"]
    raw_id_fields = ["player"]
