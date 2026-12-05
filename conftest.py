import pytest

from matches.tests.factories import make_group, make_team, make_tournament, register


@pytest.fixture
def league(db):
    """A 1-over, 3-a-side tournament with one league group of three registered teams."""
    tournament = make_tournament(overs_per_innings=1, players_per_side=3)
    teams = [make_team(name, players=3) for name in ("Avengers", "Blasters", "Chargers")]
    for team, squad in teams:
        register(tournament, team, squad)
    group = make_group(tournament, [t for t, _ in teams])
    return tournament, group, teams
