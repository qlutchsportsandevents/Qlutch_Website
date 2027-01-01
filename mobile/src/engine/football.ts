// Football, of any size. The phone's copy of sports/football.py.

import { finish, other, SIDES, SportError, type Ending, type Side } from './base.ts';

export type FootballRules = {
  periods: number;
  minutes: number;
  /** Each half of extra time. 0: straight to penalties. */
  extra_minutes: number;
  needs_winner: boolean;
  kicks: number;
};

type Entry = { side: Side; name: string; player: number | null; minute: string; period: number };
export type Goal = Entry & { own: boolean; penalty: boolean };
export type Card = Entry & { card: 'yellow' | 'red' };

export type FootballState = {
  phase: 'ready' | 'playing' | 'break' | 'shootout' | 'done';
  /** The period being played, or last played: 0 before kick-off. */
  period: number;
  /** When the period being played started; null while the clock is stopped. */
  started_at: number | null;
  score: Record<Side, number>;
  goals: Goal[];
  cards: Card[];
  kicks: Record<Side, boolean[]>;
  first_kick: Side | null;
  /** Who takes the next kick of a shoot-out; null if either may. */
  next_kick: Side | null;
  winner: Side | null;
  how: Ending | null;
};

export type FootballEvent =
  | { kind: 'start' | 'end'; at: number }
  | {
      kind: 'goal';
      side: Side;
      own: boolean;
      penalty: boolean;
      name: string;
      player: number | null;
      at: number;
    }
  | {
      kind: 'card';
      side: Side;
      card: 'yellow' | 'red';
      name: string;
      player: number | null;
      at: number;
    }
  | { kind: 'kick'; side: Side; scored: boolean; at: number };

export const newState = (): FootballState => ({
  phase: 'ready',
  period: 0,
  started_at: null,
  score: { a: 0, b: 0 },
  goals: [],
  cards: [],
  kicks: { a: [], b: [] },
  first_kick: null,
  next_kick: null,
  winner: null,
  how: null,
});

export const periodLength = (rules: FootballRules, period: number) =>
  period <= rules.periods ? rules.minutes : rules.extra_minutes;

/** Minutes on the clock when `period` starts. */
export const minutesBefore = (rules: FootballRules, period: number) =>
  Math.min(period - 1, rules.periods) * rules.minutes +
  Math.max(period - 1 - rules.periods, 0) * rules.extra_minutes;

/** '23', or '45+2' once a period runs over. */
function minute(rules: FootballRules, state: FootballState, at: number): string {
  const played = Math.floor(Math.max(at - (state.started_at ?? at), 0) / 60_000) + 1;
  const before = minutesBefore(rules, state.period);
  const length = periodLength(rules, state.period);
  return played > length ? `${before + length}+${played - length}` : String(before + played);
}

function endPeriod(rules: FootballRules, state: FootballState): void {
  state.started_at = null;
  state.phase = 'break';
  const extra = state.period > rules.periods;
  if (state.period < (extra ? rules.periods + 2 : rules.periods)) return;
  const { a, b } = state.score;
  if (a !== b) finish(state, a > b ? 'a' : 'b', extra ? 'extra_time' : 'normal');
  else if (!rules.needs_winner) finish(state, null, 'normal');
  else if (extra || !rules.extra_minutes) state.phase = 'shootout';
}

export const scored = (kicks: boolean[]) => kicks.filter(Boolean).length;

function kick(rules: FootballRules, state: FootballState, side: Side, hit: boolean): void {
  if (state.first_kick === null) state.first_kick = side;
  else if (side !== state.next_kick) {
    throw new SportError('not_their_kick', "It's the other side's kick.");
  }
  const { kicks } = state;
  kicks[side].push(hit);
  const level = kicks.a.length === kicks.b.length;
  state.next_kick = level ? state.first_kick : other(state.first_kick);
  // Decided once one side can't catch up with the kicks it has left.
  const length = Math.max(rules.kicks, kicks.a.length, kicks.b.length);
  for (const s of SIDES) {
    const them = kicks[other(s)];
    if (scored(kicks[s]) > scored(them) + length - them.length) finish(state, s, 'penalties');
  }
}

export function apply(rules: FootballRules, state: FootballState, event: FootballEvent): void {
  switch (event.kind) {
    case 'start':
      if (state.phase !== 'ready' && state.phase !== 'break') {
        throw new SportError('already_running', 'The clock is already running.');
      }
      state.period += 1;
      state.phase = 'playing';
      state.started_at = event.at;
      return;
    case 'end':
      if (state.phase !== 'playing') {
        throw new SportError('not_running', "The clock isn't running.");
      }
      endPeriod(rules, state);
      return;
    case 'kick':
      if (state.phase !== 'shootout') {
        throw new SportError('no_shootout', "There's no shoot-out.");
      }
      kick(rules, state, event.side, event.scored);
      return;
    default: {
      if (state.phase !== 'playing') {
        throw new SportError('not_running', 'Start the clock first.');
      }
      const when = { minute: minute(rules, state, event.at), period: state.period };
      const { side, name, player } = event;
      if (event.kind === 'goal') {
        state.score[side] += 1;
        const { own, penalty } = event;
        state.goals.push({ side, own, penalty, name, player, ...when });
      } else {
        state.cards.push({ side, card: event.card, name, player, ...when });
      }
    }
  }
}

export function tidy(state: FootballState): FootballState {
  if (state.phase === 'done') {
    state.started_at = null;
    state.next_kick = null;
  }
  return state;
}
