"""Refusing what no person sends."""

from __future__ import annotations

from django.http import HttpResponseBadRequest


def no_null_bytes(get_response):
    """A null byte in an address or a form can't be stored: Postgres raises an error. Only
    programs looking for holes send them, so say no here, once, for every page."""

    def middleware(request):
        sent = [request.path]
        for form in (request.GET, request.POST):
            sent += [value for _, values in form.lists() for value in values]
        if any("\x00" in value for value in sent):
            return HttpResponseBadRequest("Bad request.")
        return get_response(request)

    return middleware
