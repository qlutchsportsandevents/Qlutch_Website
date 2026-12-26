from django.contrib import admin

from .models import AccessInvite, Organiser, OrganiserMember


class MemberInline(admin.TabularInline):
    model = OrganiserMember
    extra = 0
    raw_id_fields = ("user",)


@admin.register(Organiser)
class OrganiserAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "email")
    readonly_fields = ("slug",)
    raw_id_fields = ("created_by",)
    inlines = [MemberInline]


@admin.register(AccessInvite)
class AccessInviteAdmin(admin.ModelAdmin):
    list_display = ("role", "organiser", "tournament", "uses", "max_uses", "expires_at")
    list_filter = ("role",)
    raw_id_fields = ("organiser", "tournament", "created_by")
