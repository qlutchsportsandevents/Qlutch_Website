from __future__ import annotations

import re

from django import forms

from tournaments.forms import Styled

from .models import CompanyReply

TakingPart = CompanyReply.TakingPart
#: Asked only of a company that may play.
IF_PLAYING = ("day", "surface", "ground")


class CompanyReplyForm(Styled, forms.ModelForm):
    taking_part = forms.ChoiceField(
        choices=[(t.value, t.label) for t in (TakingPart.YES, TakingPart.NO, TakingPart.MAYBE)],
        widget=forms.RadioSelect,
        error_messages={"required": "Pick one. If you aren't sure yet, pick Need time to confirm."},
    )
    day = forms.MultipleChoiceField(
        choices=CompanyReply.Day.choices, widget=forms.CheckboxSelectMultiple, required=False
    )
    surface = forms.MultipleChoiceField(
        choices=CompanyReply.Surface.choices, widget=forms.CheckboxSelectMultiple, required=False
    )
    ground = forms.MultipleChoiceField(
        choices=CompanyReply.Ground.choices, widget=forms.CheckboxSelectMultiple, required=False
    )
    suggestion = forms.CharField(
        max_length=1000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": " "}),
    )
    # Hidden from people. Only a bot fills it in.
    leave_empty = forms.CharField(required=False)

    class Meta:
        model = CompanyReply
        fields = [
            "company",
            "team_name",
            "contact_name",
            "phone",
            "email",
            "taking_part",
            "day",
            "surface",
            "ground",
            "suggestion",
        ]
        widgets = {
            "company": forms.TextInput(attrs={"autocomplete": "organization"}),
            "team_name": forms.TextInput(attrs={"autocomplete": "off"}),
            "contact_name": forms.TextInput(attrs={"autocomplete": "name"}),
            "phone": forms.TextInput(
                attrs={"type": "tel", "autocomplete": "tel", "inputmode": "tel"}
            ),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
        }
        error_messages = {
            "company": {"required": "Tell us your company's name."},
            "contact_name": {"required": "Tell us who to talk to."},
            "email": {"invalid": "Check this email address, e.g. name@company.com."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("taking_part", *IF_PLAYING):
            self.fields[name].widget.attrs["class"] = "check"
        for name in ("company", "team_name", "contact_name", "phone", "email"):
            # An empty-looking placeholder lets the stylesheet tell when something is typed.
            self.fields[name].widget.attrs["placeholder"] = " "

    def clean_phone(self) -> str:
        """Kept as +<country><number>. A bare Indian mobile number gets its +91; a number we
        can't place, such as a landline, stays as its digits."""
        typed = self.cleaned_data["phone"].strip()
        digits = "".join(c for c in typed if c in "0123456789")
        if not typed:
            return ""
        if not 8 <= len(digits) <= 15:
            raise forms.ValidationError("Check this number, e.g. 98765 43210.")
        if typed.startswith("+"):
            return f"+{digits}"
        if re.fullmatch(r"0?[6-9]\d{9}", digits):
            return f"+91{digits[-10:]}"
        if re.fullmatch(r"91[6-9]\d{9}", digits):
            return f"+{digits}"
        return digits

    def clean(self) -> dict:
        data = super().clean()
        if not (data.get("phone") or data.get("email") or self.errors.keys() & {"phone", "email"}):
            self.add_error("phone", "Give a phone number or an email, so we can reach you.")
        if data.get("taking_part") == TakingPart.NO:
            # Those questions are hidden then, but may have been answered first.
            for name in IF_PLAYING:
                self.errors.pop(name, None)
                data[name] = []
        for name in IF_PLAYING:
            data[name] = ",".join(data.get(name, []))
        return data
