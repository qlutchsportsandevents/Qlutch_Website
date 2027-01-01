from django import forms

from tournaments.forms import Styled

from .models import Organiser


class OrganiserForm(Styled, forms.ModelForm):
    whatsapp = forms.CharField(label="WhatsApp number", max_length=20)

    class Meta:
        model = Organiser
        fields = ["name", "whatsapp", "email"]
        labels = {"email": "Email for new entries"}

    def clean_whatsapp(self) -> str:
        """Forgive +, spaces and dashes; a bare Indian mobile number gets its country code."""
        digits = "".join(c for c in self.cleaned_data["whatsapp"] if c.isdigit())
        return f"91{digits}" if len(digits) == 10 else digits
