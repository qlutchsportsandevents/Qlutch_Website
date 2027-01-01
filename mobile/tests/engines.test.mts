// The phone's engines against the matches Python played: `sports/tests/vectors.json` and
// `scoring/tests/vectors.json`. A difference here means a score on the phone could differ
// from the score everyone else sees.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { cleanName, SportError } from '../src/engine/base.ts';
import * as cricket from '../src/engine/cricket.ts';
import { PRESETS } from '../src/lib/presets.ts';
import { DEFAULTS, replay, type SportId } from '../src/engine/sport.ts';
import { resultText, scoreText } from '../src/engine/words.ts';

const load = (path: string) =>
  JSON.parse(readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8'));

const sports = load('sports/tests/vectors.json');

test('the usual rules are the same', () => {
  assert.deepEqual(DEFAULTS, sports.defaults);
  assert.deepEqual(PRESETS, sports.presets);
});

for (const sport of Object.keys(DEFAULTS)) {
  test(`${sport}: every shared match ends the same way`, () => {
    const matches = sports.matches.filter((m: { sport: string }) => m.sport === sport);
    assert.ok(matches.length > 10);
    for (const m of matches) {
      const state = replay(m.sport, m.rules, m.events);
      assert.deepEqual(state, m.state, JSON.stringify(m.rules));
      assert.equal(scoreText(m.sport, state), m.score);
      assert.equal(resultText(m.sport, state, { a: 'Kings', b: 'Queens' }), m.result);
    }
  });
}

test('names are cleaned the same way', () => {
  for (const [typed, kept] of sports.names) {
    assert.equal(cleanName(typed, 6), kept, JSON.stringify(typed));
  }
});

test('the same things are refused, for the same reason', () => {
  for (const r of sports.refused) {
    assert.throws(
      () => replay(r.sport as SportId, r.rules, r.events),
      (e) => e instanceof SportError && e.code === r.error,
      JSON.stringify(r),
    );
  }
});

const games = process.env.CRICKET_VECTORS
  ? JSON.parse(readFileSync(process.env.CRICKET_VECTORS, 'utf8')) // a bigger set, for a deeper check
  : load('scoring/tests/vectors.json');

test('cricket: the usual rules are the same', () => {
  assert.deepEqual(cricket.DEFAULT_RULES, games.default_rules);
});

test('cricket: every shared match, ball by ball', () => {
  let refused = 0;
  for (const [n, m] of games.matches.entries()) {
    const setup: cricket.Setup = {
      rules: m.rules,
      size: m.size,
      batting_first: m.batting_first,
    };
    const log: cricket.BallEvent[] = [];
    for (const [i, [raw, error]] of m.tries.entries()) {
      const event = { ...cricket.DOT, ...raw };
      const where = `match ${n}, try ${i}: ${JSON.stringify(raw)}`;
      if (error === null) {
        assert.doesNotThrow(() => cricket.replay(setup, [...log, event]), where);
        log.push(event);
      } else {
        refused += 1;
        assert.throws(
          () => cricket.replay(setup, [...log, event]),
          (e) => e instanceof SportError && e.code === error,
          `${where} should be ${error}`,
        );
      }
    }
    const state = cricket.replay(setup, log);
    // `over_charged` is the phone's own working; Python keeps it on the over.
    const innings = state.innings.map(({ over_charged: _, ...inn }) => ({
      ...inn,
      barred_bowlers: [...inn.barred_bowlers].sort(),
    }));
    assert.deepEqual(innings, m.innings, `match ${n}`);
    assert.equal(state.finished, m.finished);
    const now = cricket.current(state);
    if (m.available) assert.deepEqual(cricket.availableBatters(setup, now), m.available);
    if (m.eligible) assert.deepEqual(cricket.eligibleBowlers(setup, now), m.eligible);
    const names = { a: 'Kings', b: 'Queens' };
    assert.deepEqual(cricket.result(setup, state, names), m.result);
    const words = state.innings.map((inn) =>
      inn.batters.map((b) => cricket.dismissal(b, (p) => p)),
    );
    assert.deepEqual(words, m.dismissals);
  }
  assert.ok(refused > games.matches.length, 'the vectors should try impossible balls too');
});
