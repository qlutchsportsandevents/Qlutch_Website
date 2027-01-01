from __future__ import annotations

import re

from django import forms

from core.names import MESSAGE, is_rude
from tournaments.forms import Styled

from .models import PlayerProfile

PHONE = re.compile(r"^\+?[0-9 ]{10,16}$")


class ProfileForm(Styled, forms.ModelForm):
    class Meta:
        model = PlayerProfile
        fields = [
            "display_name",
            "phone",
            "playing_role",
            "batting_hand",
            "bowling_style",
            "area",
            "looking_for_team",
        ]
        labels = {
            "display_name": "Name on scorecards",
            "phone": "Phone",
            "playing_role": "Role",
            "batting_hand": "Bats",
            "bowling_style": "Bowling",
            "area": "Area",
            "looking_for_team": "I'm looking for a team",
        }
        help_texts = {
            "phone": "Only you, your captains and Qlutch staff can see it.",
            "bowling_style": "e.g. Right-arm medium, Left-arm spin",
            "area": "Where in Chennai you play, e.g. Velachery",
        }
        widgets = {
            "phone": forms.TextInput(
                attrs={"type": "tel", "autocomplete": "tel", "inputmode": "tel"}
            ),
            "display_name": forms.TextInput(attrs={"autocomplete": "name"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("playing_role", "batting_hand"):
            field = self.fields[name]
            field.choices = [("", "Not set"), *list(field.choices)[1:]]

    def clean_display_name(self):
        name = " ".join(self.cleaned_data["display_name"].split())
        if not name:
            raise forms.ValidationError("Enter your name.")
        if is_rude(name):
            raise forms.ValidationError(MESSAGE)
        return name

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        if phone and not PHONE.match(phone):
            raise forms.ValidationError("Enter a phone number, e.g. +91 98765 43210.")
        return phone
