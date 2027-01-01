import assert from 'node:assert/strict';
import { test } from 'node:test';

import { changes, reminders } from '../src/lib/reminderPlan.ts';

const MIN = 60_000;
const NOW = Date.parse('2027-02-14T10:00:00Z');
const match = (id: number, minutes: number | null, more = {}) => ({
  id,
  status: 'scheduled',
  scheduled_at: minutes === null ? null : new Date(NOW + minutes * MIN).toISOString(),
  tournament: 'Chennai Cup',
  a: { name: 'Kings' },
  b: { name: 'Queens' },
  ...more,
});

test('one reminder, well before each match still to come', () => {
  const set = reminders(
    [
      match(1, 150),
      match(2, 89), // too late for one
      match(3, null),
      match(4, 150, { status: 'live' }),
      match(5, 150, { status: 'abandoned' }),
      match(6, 150, { scheduled_at: 'nonsense' }),
    ],
    NOW,
  );
  assert.deepEqual(set.map((r) => r.id), ['match-1']);
  assert.equal(set[0].at, NOW + 60 * MIN);
  assert.equal(set[0].title, 'You’re scoring Kings v Queens');
  assert.match(set[0].body, /^Chennai Cup: Sun 14 Feb, /);
});

test('only what is different changes', () => {
  const set = reminders([match(1, 150), match(2, 180), match(3, 210)], NOW);
  assert.deepEqual(changes(set, set), { cancel: [], add: [] });
  // 2 is put back an hour, 3 is someone else's now, 4 is new.
  const wanted = reminders([match(1, 150), match(2, 240), match(4, 260)], NOW);
  const { cancel, add } = changes(set, wanted);
  assert.deepEqual(cancel, ['match-2', 'match-3']);
  assert.deepEqual(add.map((r) => r.id), ['match-2', 'match-4']);
  assert.deepEqual(changes(set, []).cancel.length, 3);
});
