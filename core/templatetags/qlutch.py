"""Small display helpers for the Pit Wall look."""

from __future__ import annotations

import re

from django import template

register = template.Library()


@register.filter
def team_code(team) -> str:
    """A three-letter code for a team, as on a timing tower: "Velachery Vipers" -> "VEL"."""
    name = getattr(team, "name", team) or ""
    letters = re.sub(r"[^A-Za-z]", "", name.split()[0] if name.split() else "")
    return (letters[:3] or name[:3]).upper()
