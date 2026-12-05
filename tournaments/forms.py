"""Staff forms. Every widget gets the shared `.input` style; services do the real checks."""

from __future__ import annotations

from django import forms

from teams.models import Team

from .models import RULE_FIELDS, Registration, Tournament, TournamentRules
from .services import FixturePlan


class Styled:
    """Give every widget the design system's input class."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            w = f.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs.setdefault("class", "check")
            elif not isinstance(w, forms.CheckboxSelectMultiple):
                w.attrs.setdefault("class", "input")


class TournamentForm(Styled, forms.ModelForm):
    class Meta:
        model = Tournament
        fields = [
            "name",
            "format",
            "venue",
            "starts_on",
            "ends_on",
            "entry_fee",
            "max_teams",
            "is_public",
        ]
        widgets = {
            "starts_on": forms.DateInput(attrs={"type": "date"}),
            "ends_on": forms.DateInput(attrs={"type": "date"}),
        }
        labels = {"is_public": "Show on the public site"}


class RulesForm(Styled, forms.ModelForm):
    class Meta:
        model = TournamentRules
        fields = [
            *RULE_FIELDS,
            "points_win",
            "points_tie",
            "points_no_result",
            "points_loss",
            "min_balls_for_strike_rate",
            "min_balls_for_economy",
        ]
        help_texts = {"retire_at_runs": "0 means batters never have to retire."}


class FixturePlanForm(Styled, forms.Form):
    groups = forms.TypedChoiceField(
        choices=[(2, "2 groups"), (4, "4 groups")], coerce=int, initial=2, required=False
    )
    qualifiers = forms.TypedChoiceField(coerce=int, initial=0, required=False)
    third_place = forms.BooleanField(required=False, label="Third-place play-off")
    double_round_robin = forms.BooleanField(
        required=False, label="Play each team twice (double round robin)"
    )
    first_match_at = forms.DateTimeField(
        required=False,
        label="First match starts",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )
    minutes_between = forms.IntegerField(
        required=False, min_value=0, max_value=600, initial=45, label="Minutes between matches"
    )

    def __init__(self, *args, tournament: Tournament, **kwargs):
        super().__init__(*args, **kwargs)
        fmt = tournament.format
        if fmt == Tournament.Format.ROUND_ROBIN:
            del self.fields["groups"]
            self.fields["qualifiers"].label = "Play-offs after the league"
            self.fields["qualifiers"].choices = [
                (0, "None: the league decides it"),
                (2, "Top 2: a final"),
                (4, "Top 4: semi-finals and a final"),
                (8, "Top 8: quarter-finals onwards"),
            ]
        elif fmt == Tournament.Format.GROUPS_KNOCKOUT:
            self.fields["qualifiers"].label = "Teams through from each group"
            self.fields["qualifiers"].choices = [(1, "1 per group"), (2, "2 per group")]
            self.fields["qualifiers"].initial = 2
        else:
            del self.fields["groups"], self.fields["qualifiers"], self.fields["double_round_robin"]

    def plan(self) -> FixturePlan:
        d = self.cleaned_data
        return FixturePlan(
            groups=d.get("groups") or 2,
            qualifiers=d.get("qualifiers") or 0,
            third_place=d.get("third_place", False),
            double_round_robin=d.get("double_round_robin", False),
            first_match_at=d.get("first_match_at"),
            minutes_between=d.get("minutes_between") or 0,
        )


class FixtureForm(Styled, forms.Form):
    team_a = forms.ModelChoiceField(
        Team.objects.none(), required=False, empty_label="Undecided", label="Team 1"
    )
    team_b = forms.ModelChoiceField(
        Team.objects.none(), required=False, empty_label="Undecided", label="Team 2"
    )
    scheduled_at = forms.DateTimeField(
        required=False,
        label="Starts",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )
    venue = forms.CharField(required=False, max_length=120)

    def __init__(self, *args, tournament: Tournament | None, **kwargs):
        super().__init__(*args, **kwargs)
        teams = Team.objects.all()
        if tournament is not None:
            teams = teams.filter(
                registrations__tournament=tournament,
                registrations__status=Registration.Status.APPROVED,
            )
        for name in ("team_a", "team_b"):
            self.fields[name].queryset = teams


class AddTeamForm(Styled, forms.Form):
    team = forms.ModelChoiceField(Team.objects.none(), empty_label="Pick a team")

    def __init__(self, *args, tournament: Tournament, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["team"].queryset = Team.objects.exclude(registrations__tournament=tournament)


class ScorerForm(Styled, forms.Form):
    email = forms.EmailField(label="Scorer's email")
