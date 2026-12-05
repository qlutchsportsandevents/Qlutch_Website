from dataclasses import fields

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from accounts.models import PlayerProfile
from scoring import Rules, TieHandling
from scoring.mvp import MvpWeights
from scoring.standings import PointsSystem
from tournaments.models import RULE_FIELDS, Award, Tournament, TournamentRules

pytestmark = pytest.mark.django_db


def test_every_engine_rule_has_a_tournament_field():
    """Adding a rule to scoring.Rules without a TournamentRules field fails here."""
    model_fields = {f.name for f in TournamentRules._meta.get_fields()}
    assert set(RULE_FIELDS) == {f.name for f in fields(Rules)}
    assert set(RULE_FIELDS) <= model_fields


def test_defaults_match_the_engine():
    t = Tournament.objects.create(name="Cup")
    rules = TournamentRules.objects.create(tournament=t)
    assert rules.to_rules() == Rules()
    assert rules.points_system() == PointsSystem()
    assert rules.mvp() == MvpWeights()


def test_custom_rules_round_trip():
    t = Tournament.objects.create(name="Cup")
    rules = TournamentRules.objects.create(
        tournament=t, overs_per_innings=5, retire_at_runs=25, tie_handling=TieHandling.SHARED
    )
    engine = rules.to_rules()
    assert (engine.overs_per_innings, engine.retire_at_runs) == (5, 25)
    assert engine.tie_handling is TieHandling.SHARED


def test_rules_or_default_without_a_rules_row():
    t = Tournament.objects.create(name="Cup")
    assert t.rules_or_default.to_rules() == Rules()


@pytest.mark.parametrize(
    "kwargs",
    [{"overs_per_innings": 0}, {"super_over_wickets": 0}, {"mvp_weights": {"run": "lots"}}],
)
def test_clean_rejects_invalid_rules(kwargs):
    rules = TournamentRules(tournament=Tournament.objects.create(name="Cup"), **kwargs)
    with pytest.raises(ValidationError):
        rules.clean()


def test_slugs_are_unique():
    a = Tournament.objects.create(name="Qlutch Cup")
    b = Tournament.objects.create(name="Qlutch Cup")
    assert (a.slug, b.slug) == ("qlutch-cup", "qlutch-cup-2")


def test_award_override_needs_a_reason():
    t = Tournament.objects.create(name="Cup")
    p = PlayerProfile.objects.create(display_name="Ravi")
    with pytest.raises(IntegrityError):
        Award.objects.create(tournament=t, kind=Award.Kind.TOP_BATTER, player=p, is_override=True)
