"""vectors.json is what the engine says now, so the phone's copy is checked against today's
rules. If this fails after a deliberate change, run `python -m scoring.tests.make_vectors`,
then make mobile/src/engine/cricket.ts agree (`npm test` in mobile/)."""

import json

from . import make_vectors


def test_vectors_are_up_to_date():
    saved = json.loads(make_vectors.FILE.read_text())
    assert saved == json.loads(json.dumps(make_vectors.build()))
