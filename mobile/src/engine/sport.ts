// Every sport but cricket: the phone's copy of sports/engine.py.

import { cleanName, finish, other, SIDES, SportError, whole, type Side } from './base.ts';
import * as football from './football.ts';
import * as rally from './rally.ts';

export type SportId = rally.RallySport | 'football';

export type Rules<S extends SportId = SportId> = S extends 'football'
  ? football.FootballRules
  : rally.RallyRules;
export type State<S extends SportId = SportId> = S extends 'football'
  ? football.FootballState
  : rally.RallyState;

type Closing =
  | { kind: 'retire' | 'walkover'; side: Side; at: number }
  | { kind: 'abandon'; at: number };
export type SportEvent = rally.RallyEvent | football.FootballEvent | Closing;

const RALLY = { win_by: 2, cap: null, last_points: null, side_out: false, doubles: false };

/** How each sport is played unless the match says otherwise. */
export const DEFAULTS: { [S in SportId]: Rules<S> } = {
  badminton: { ...RALLY, best_of: 3, points: 21, cap: 30 },
  pickleball: { ...RALLY, best_of: 3, points: 11, side_out: true, doubles: true },
  volleyball: { ...RALLY, best_of: 3, points: 25, last_points: 15, doubles: true },
  football: { periods: 2, minutes: 45, extra_minutes: 0, needs_winner: false, kicks: 5 },
};

type Limit = readonly [number, number];
const LIMITS: Record<string, Limit> = {
  points: [1, 99],
  win_by: [1, 2],
  minutes: [1, 90],
  extra_minutes: [0, 30],
  kicks: [1, 10],
};
const CHOICES: Record<string, readonly number[]> = { best_of: [1, 3, 5, 7], periods: [1, 2, 4] };
const OPTIONAL: Record<string, Limit> = { cap: [1, 199], last_points: [1, 99] };

const KINDS = {
  rally: ['serve', 'rally', 'retire', 'walkover', 'abandon'],
  football: ['start', 'end', 'goal', 'card', 'kick', 'retire', 'walkover', 'abandon'],
};
const SIDELESS = ['start', 'end', 'abandon'];
const LATEST = 4_102_444_800_000;

const known = (sport: string): sport is SportId => Object.hasOwn(DEFAULTS, sport);

/** The sport's rules with `rules` on top. Throws if they can't be played. */
export function cleanRules<S extends SportId>(sport: S, rules: object = {}): Rules<S> {
  if (!known(sport)) throw new SportError('bad_sport', "Qlutch can't score that sport yet.");
  const full: Record<string, unknown> = { ...DEFAULTS[sport] };
  for (const [key, value] of Object.entries(rules)) {
    if (!Object.hasOwn(full, key)) throw new SportError('bad_rules', `Unknown rule: ${key}.`);
    let ok: boolean;
    if (CHOICES[key]) ok = CHOICES[key].includes(value as number);
    else if (OPTIONAL[key]) ok = value === null || whole(value, ...OPTIONAL[key]);
    else if (LIMITS[key]) ok = whole(value, ...LIMITS[key]);
    else ok = typeof value === 'boolean';
    if (!ok) throw new SportError('bad_rules', `That isn't a value for ${key}.`);
    full[key] = value;
  }
  if (typeof full.cap === 'number' && full.cap < (full.points as number)) {
    throw new SportError('bad_rules', "The cap can't be below the points to win.");
  }
  return full as Rules<S>;
}

const bad = (message: string) => new SportError('bad_event', message);

/** Only the keys the engines know, each of the right type. */
export function cleanEvent(sport: SportId, raw: unknown): SportEvent {
  const kinds = sport === 'football' ? KINDS.football : KINDS.rally;
  const event = (raw ?? {}) as Record<string, unknown>;
  const kind = event.kind as string;
  if (!kinds.includes(kind)) throw bad("That can't happen in this sport.");
  const clean: Record<string, unknown> = { kind };
  if (!SIDELESS.includes(kind)) {
    if (!SIDES.includes(event.side as Side)) throw bad('Which side?');
    clean.side = event.side;
  }
  if (kind === 'goal') {
    clean.own = event.own === true;
    clean.penalty = event.penalty === true;
  }
  if (kind === 'card') {
    if (event.card !== 'yellow' && event.card !== 'red') throw bad('Yellow or red?');
    clean.card = event.card;
  }
  if (kind === 'kick') {
    if (typeof event.scored !== 'boolean') throw bad('Scored or missed?');
    clean.scored = event.scored;
  }
  if (kind === 'goal' || kind === 'card') {
    clean.name = cleanName(event.name, 40);
    clean.player = whole(event.player, 1, Number.MAX_SAFE_INTEGER) ? event.player : null;
  }
  if (!whole(event.at, 0, LATEST)) throw bad('When did it happen?');
  clean.at = event.at;
  return clean as SportEvent;
}

/** Apply an ending any sport can have. True if `event` was one. */
function calledOff(state: State, event: SportEvent): boolean {
  if (event.kind === 'abandon') {
    finish(state, null, 'abandoned');
  } else if (event.kind === 'walkover') {
    if (state.phase !== 'ready') {
      throw new SportError('already_started', 'The match has started: retire them instead.');
    }
    finish(state, other(event.side), 'walkover');
  } else if (event.kind === 'retire') {
    if (state.phase === 'ready') {
      throw new SportError('not_started', "The match hasn't started: give a walkover instead.");
    }
    finish(state, other(event.side), 'retired');
  } else {
    return false;
  }
  return true;
}

/** The match after `events`. Throws SportError at the first one the rules don't allow. */
export function replay<S extends SportId>(
  sport: S,
  rules: object,
  events: readonly unknown[],
): State<S> {
  const full = cleanRules(sport, rules);
  const state: State = sport === 'football' ? football.newState() : rally.newState();
  for (const raw of events) {
    if (state.phase === 'done') {
      throw new SportError('match_over', 'The match is over. Undo first to change it.');
    }
    const event = cleanEvent(sport, raw);
    if (calledOff(state, event)) continue;
    if (sport === 'football') {
      football.apply(
        full as football.FootballRules,
        state as football.FootballState,
        event as football.FootballEvent,
      );
    } else {
      rally.apply(
        full as rally.RallyRules,
        sport as rally.RallySport,
        state as rally.RallyState,
        event as rally.RallyEvent,
      );
    }
  }
  const done =
    sport === 'football'
      ? football.tidy(state as football.FootballState)
      : rally.tidy(state as rally.RallyState);
  return done as State<S>;
}
