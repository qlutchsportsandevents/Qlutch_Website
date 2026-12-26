from django.contrib import admin

from .models import CompanyReply


@admin.register(CompanyReply)
class CompanyReplyAdmin(admin.ModelAdmin):
    list_display = ["company", "contact_name", "taking_part", "status", "created_at"]
    list_filter = ["status", "taking_part"]
    search_fields = ["company", "contact_name", "email", "phone"]
