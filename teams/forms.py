from __future__ import annotations

from django import forms

from tournaments.forms import Styled


class TeamForm(Styled, forms.Form):
    name = forms.CharField(max_length=60, label="Team name")
    home_area = forms.CharField(
        max_length=60, required=False, label="Home area", help_text="e.g. Velachery"
    )
