from django import forms


class ReportForm(forms.Form):
    reason = forms.CharField(
        label="What's wrong with it?",
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 4, "class": "input h-auto min-h-28 py-3"}),
    )
