from __future__ import annotations

import pytest

from core.names import is_rude


@pytest.mark.parametrize(
    "name", ["Shit FC", "the FUCKERS", "sh1t kings", "Bítch", "team_fuck_yeah", "Punda 11"]
)
def test_abuse_is_refused(name):
    assert is_rude(name)


@pytest.mark.parametrize(
    "name",
    # Real names and places, some with such a word inside them.
    [
        "Scunthorpe",
        "Ashit Kumar",
        "Dikshit",
        "Randi",
        "Dick",
        "Harshita",
        "Mishito",
        "Kunti",
        "Velachery Vipers",
        "சென்னை",
        "11 Stars",
        "Kings 🏏",
        "",
        "Pundarik",
        "Gandhi",
        "A$AP",
    ],
)
def test_real_names_are_fine(name):
    assert not is_rude(name)
