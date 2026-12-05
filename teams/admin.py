from django.contrib import admin

from .models import Team, TeamInvite, TeamMembership


class MembershipInline(admin.TabularInline):
    model = TeamMembership
    extra = 0
    raw_id_fields = ["player"]


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ["name", "home_area", "created_at"]
    search_fields = ["name", "home_area"]
    inlines = [MembershipInline]


@admin.register(TeamInvite)
class TeamInviteAdmin(admin.ModelAdmin):
    list_display = ["team", "token", "uses", "max_uses", "expires_at"]
    readonly_fields = ["token", "uses"]
