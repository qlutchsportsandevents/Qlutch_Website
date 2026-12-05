"""Ball <-> event mapping and the database constraints that guard the log."""

import uuid

import pytest
from django.db import IntegrityError, connection, transaction

from matches.engine_io import ball_snapshot, ball_to_event, event_fields
from matches.models import Ball, Match
from scoring import BallEvent, End, EventKind, Extra, PenaltyTo, Wicket, WicketType

from .factories import make_player, make_team

pytestmark = pytest.mark.django_db


@pytest.fixture
def match():
    a, b = make_team("Ants", 2), make_team("Bees", 2)
    return Match.objects.create(team_a=a[0], team_b=b[0])


@pytest.fixture
def players():
    return [make_player().pk for _ in range(5)]


@pytest.mark.parametrize(
    "make",
    [
        lambda p: BallEvent(striker=p[0], non_striker=p[1], bowler=p[2], runs=4, boundary=True),
        lambda p: BallEvent(
            striker=p[0],
            non_striker=p[1],
            bowler=p[2],
            extra=Extra.NO_BALL,
            extra_runs=2,
            no_ball_extra=Extra.LEG_BYE,
        ),
        lambda p: BallEvent(
            striker=p[0],
            non_striker=p[1],
            bowler=p[2],
            runs=1,
            wicket=Wicket(WicketType.RUN_OUT, p[1], fielders=(p[3], p[4]), end=End.NON_STRIKER),
        ),
        lambda p: BallEvent(kind=EventKind.PENALTY, penalty_runs=5, penalty_to=PenaltyTo.FIELDING),
        lambda p: BallEvent(
            kind=EventKind.RETIREMENT,
            striker=p[0],
            non_striker=p[1],
            wicket=Wicket(WicketType.RETIRED_HURT, p[0]),
        ),
        lambda p: BallEvent(striker=p[0], non_striker=None, bowler=p[3], bowler_replaced=True),
    ],
)
def test_event_survives_a_round_trip_through_the_table(match, players, make):
    ev = make(players)
    ball = Ball.objects.create(match=match, seq=0, **event_fields(ev))
    ball.refresh_from_db()
    assert ball_to_event(ball) == BallEvent(**{**_as_kwargs(ev), "id": str(ball.pk)})
    assert ball_snapshot(ball)["seq"] == 0


def _as_kwargs(ev):
    return {f: getattr(ev, f) for f in ev.__slots__}


def test_three_fielders_do_not_fit(players):
    ev = BallEvent(wicket=Wicket(WicketType.RUN_OUT, players[0], fielders=tuple(players[1:4])))
    with pytest.raises(ValueError, match="two fielders"):
        event_fields(ev)


def test_wicket_fields_must_be_consistent(match, players):
    with pytest.raises(IntegrityError), transaction.atomic():
        Ball.objects.create(match=match, seq=0, wicket_type="bowled")
    with pytest.raises(IntegrityError), transaction.atomic():
        Ball.objects.create(match=match, seq=0, player_out_id=players[0])
    with pytest.raises(IntegrityError), transaction.atomic():
        Ball.objects.create(
            match=match,
            seq=0,
            wicket_type="run_out",
            player_out_id=players[0],
            second_fielder_id=players[1],
        )


def test_runs_are_bounded(match):
    with pytest.raises(IntegrityError), transaction.atomic():
        Ball.objects.create(match=match, seq=0, runs=8)


def test_seq_is_unique_per_match_but_checked_at_commit(match):
    """Deferred, so inserting a missed ball can shift seqs through a duplicate state."""
    first = Ball.objects.create(match=match, seq=0)
    duplicate = Ball.objects.create(match=match, seq=0)  # no error yet
    duplicate.seq = 1
    duplicate.save()
    check_constraints_now()  # resolved before commit: fine; checks are now immediate
    with pytest.raises(IntegrityError):
        Ball.objects.create(match=match, seq=first.seq)


def check_constraints_now():
    with connection.cursor() as c:
        c.execute("SET CONSTRAINTS ALL IMMEDIATE")


def test_teams_must_differ(match):
    with pytest.raises(IntegrityError), transaction.atomic():
        Match.objects.create(team_a=match.team_a, team_b=match.team_a)


def test_labels(match):
    assert str(match) == "Ants v Bees"
    assert str(Match(number=3, team_a_source="A1", team_b_source="Winner SF1")) == (
        "Match 3: A1 v Winner SF1"
    )
    assert str(Match()) == "TBD v TBD"
    assert Match().batting_first is None
    ball = Ball(match=match, seq=4, id=uuid.UUID(int=0))
    assert str(ball) == f"{match.pk}#4 delivery"
