"""The form companies fill in, and the staff page with what they said."""

from __future__ import annotations

import csv
import uuid
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from core.permissions import is_admin

from . import event, services
from .forms import CompanyReplyForm
from .models import CompanyReply

SESSION_KEY = "company_reply"


def admin_required(view):
    """Qlutch's own staff only: replies hold people's phone numbers and emails."""

    @login_required
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not is_admin(request.user):
            raise PermissionDenied("Qlutch only.")
        return view(request, *args, **kwargs)

    return wrapped


def _key(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError:
        return uuid.uuid4()


def _page(request, template: str, **context):
    site = settings.SITE_URL.rstrip("/")
    return render(
        request,
        template,
        {
            "event": event,
            "whatsapp": settings.QLUTCH_WHATSAPP,
            "page_url": site + reverse("corporate:form"),
            "image_url": site + static("icons/icon-512.png"),
            **context,
        },
    )


@never_cache
def form(request):
    """Open to anyone with the link: no account, and nothing about the visitor is kept beyond
    what they type."""
    key = _key(request.POST.get("key", ""))
    answers = CompanyReplyForm(request.POST or None)
    paused = False
    if request.method == "POST" and answers.is_valid():
        paused = services.too_many()
        if not paused:
            reply = services.save_reply(answers, key)
            request.session[SESSION_KEY] = reply.pk
            return redirect("corporate:thanks")
    return _page(
        request,
        "corporate/form.html",
        form=answers,
        key=key,
        paused=paused,
        late=timezone.localdate() > event.REPLY_BY,
    )


@never_cache
@require_GET
def thanks(request):
    reply = CompanyReply.objects.filter(pk=request.session.get(SESSION_KEY)).first()
    if reply is None:
        return redirect("corporate:form")
    text = f"Hi Qlutch, this is {reply.contact_name} from {reply.company}, about the {event.NAME}."
    return _page(request, "corporate/thanks.html", reply=reply, whatsapp_text=text)


def _shown(request, replies: list[CompanyReply]) -> tuple[str, list[CompanyReply]]:
    chosen = request.GET.get("show", "")
    if chosen not in CompanyReply.Status.values:
        return "", replies
    return chosen, [r for r in replies if r.status == chosen]


@never_cache
@admin_required
@require_GET
def replies(request):
    everything = list(CompanyReply.objects.all())
    chosen, shown = _shown(request, everything)
    filters = [("", "All", len(everything))] + [
        (value, name, sum(r.status == value for r in everything))
        for value, name in CompanyReply.Status.choices
    ]
    return render(
        request,
        "corporate/replies.html",
        {
            "event": event,
            "any": bool(everything),
            "replies": shown,
            "chosen": chosen,
            "filters": filters,
            "totals": services.totals(everything),
            "statuses": CompanyReply.Status.choices,
            "form_url": request.build_absolute_uri(reverse("corporate:form")),
        },
    )


@admin_required
@require_POST
def status(request, pk: int):
    reply = get_object_or_404(CompanyReply, pk=pk)
    try:
        services.set_status(reply, request.POST.get("status", ""), by=request.user)
    except ValueError:
        messages.error(request, "Pick a status from the list.")
    else:
        messages.success(request, f"{reply.company}: {reply.get_status_display().lower()}.")
    chosen = request.POST.get("show", "")
    here = reverse("corporate:replies")
    return redirect(f"{here}?show={chosen}" if chosen in CompanyReply.Status.values else here)


def _cell(value) -> str:
    """Text for a spreadsheet. Anyone can fill in the form, so nothing they typed may start a
    formula."""
    text = str(value)
    return f"'{text}" if text.lstrip().startswith(("=", "+", "-", "@")) else text


@never_cache
@admin_required
@require_GET
def download(request):
    today = timezone.localdate()
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="company-replies-{today}.csv"'
    response.write("\ufeff")  # so Excel reads names in any script
    rows = csv.writer(response)
    rows.writerow(
        [
            "Company",
            "Contact person",
            "Phone",
            "Email",
            "Team name",
            "Taking part",
            "Preferred day",
            "Pitch",
            "Ground",
            "Suggestions",
            "Status",
            "Replied",
            "Late",
        ]
    )
    for r in CompanyReply.objects.all():
        rows.writerow(
            _cell(v)
            for v in [
                r.company,
                r.contact_name,
                # Two groups, or Excel shows a long number as 9.2E+11.
                f"{r.phone[1:3]} {r.phone[3:]}" if r.whatsapp else r.phone,
                r.email,
                r.team_name,
                r.get_taking_part_display(),
                "; ".join(r.day_names),
                "; ".join(r.surface_names),
                "; ".join(r.ground_names),
                r.suggestion,
                r.get_status_display(),
                f"{timezone.localtime(r.created_at):%Y-%m-%d %H:%M}",
                "Yes" if r.is_late else "",
            ]
        )
    return response
