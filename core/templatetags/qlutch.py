"""Small display helpers for the Pit Wall look."""

from __future__ import annotations

import re

from django import template
from django.urls import reverse

register = template.Library()


@register.simple_tag
def match_url(match, page: str = "live") -> str:
    """A public page of a match: by its code for a quick match, by its number otherwise."""
    if match.share_code:
        return reverse(f"shared:{'match' if page == 'live' else page}", args=[match.share_code])
    return reverse(f"public:{page}", args=[match.pk])


@register.filter
def team_code(team) -> str:
    """A three-letter code for a team, as on a timing tower: "Velachery Vipers" -> "VEL"."""
    name = getattr(team, "name", team) or ""
    letters = re.sub(r"[^A-Za-z]", "", name.split()[0] if name.split() else "")
    return (letters[:3] or name[:3]).upper()
