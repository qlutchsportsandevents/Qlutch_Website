// Badminton, pickleball and volleyball. The phone's copy of sports/rally.py.

import { finish, other, SIDES, SportError, type Ending, type Side } from './base.ts';

export type RallySport = 'badminton' | 'pickleball' | 'volleyball';

export type RallyRules = {
  best_of: number;
  points: number;
  win_by: number;
  /** The score that wins outright, even by one. */
  cap: number | null;
  /** Points for the last game, if they differ. */
  last_points: number | null;
  /** Only the serving side scores (pickleball). */
  side_out: boolean;
  doubles: boolean;
};

export type Game = { a: number; b: number; winner: Side | null };

export type RallyState = {
  phase: 'ready' | 'playing' | 'done';
  games: Game[];
  won: Record<Side, number>;
  server: Side | null;
  /** Side-out pickleball doubles only: 1 or 2. */
  server_no: number | null;
  serve_from: 'left' | 'right' | null;
  first_server: Side | null;
  /** No rally played yet in this game, so who serves first can still be changed. */
  fresh: boolean;
  /** Sides one rally away from the game, and from the match. */
  game_point: Side[];
  match_point: Side[];
  /** How many times the sides have changed ends. */
  ends: number;
  winner: Side | null;
  how: Ending | null;
};

export type RallyEvent = { kind: 'serve' | 'rally'; side: Side; at: number };

const newGame = (): Game => ({ a: 0, b: 0, winner: null });

export const newState = (): RallyState => ({
  phase: 'ready',
  games: [newGame()],
  won: { a: 0, b: 0 },
  server: null,
  server_no: null,
  serve_from: null,
  first_server: null,
  fresh: true,
  game_point: [],
  match_point: [],
  ends: 0,
  winner: null,
  how: null,
});

export const needed = (rules: RallyRules) => Math.floor(rules.best_of / 2) + 1;

/** Points to win the game being played. */
export function target(rules: RallyRules, state: RallyState): number {
  const decider = state.games.length === rules.best_of;
  return decider && rules.last_points ? rules.last_points : rules.points;
}

function wins(rules: RallyRules, goal: number, mine: number, theirs: number): boolean {
  if (rules.cap && mine >= Math.max(rules.cap, goal)) return true;
  return mine >= goal && mine - theirs >= rules.win_by;
}

function newGameServer(rules: RallyRules, state: RallyState, server: Side): void {
  state.server = server;
  state.first_server = server;
  // The side serving first in a game gets one server, not two ("0-0-2").
  state.server_no = rules.side_out && rules.doubles ? 2 : null;
}

function outlook(rules: RallyRules, sport: RallySport, state: RallyState): void {
  state.game_point = [];
  state.match_point = [];
  state.serve_from = null;
  if (state.phase !== 'playing' || !state.server) return;
  const game = state.games[state.games.length - 1];
  const goal = target(rules, state);
  for (const side of SIDES) {
    const scores = !rules.side_out || side === state.server;
    if (scores && wins(rules, goal, game[side] + 1, game[other(side)])) {
      state.game_point.push(side);
      if (state.won[side] + 1 === needed(rules)) state.match_point.push(side);
    }
  }
  if (sport === 'badminton' || (sport === 'pickleball' && !rules.doubles)) {
    state.serve_from = game[state.server] % 2 === 0 ? 'right' : 'left';
  }
}

function rally(rules: RallyRules, sport: RallySport, state: RallyState, side: Side): void {
  const game = state.games[state.games.length - 1];
  const goal = target(rules, state);
  state.fresh = false;
  if (rules.side_out && side !== state.server) {
    // The serving side lost the rally: no point, and the serve moves on.
    if (state.server_no === 1) {
      state.server_no = 2;
    } else {
      state.server = side;
      state.server_no = rules.doubles ? 1 : null;
    }
    return;
  }
  game[side] += 1;
  state.server = side;
  // In the last game the sides also change ends when the leader gets half way.
  if (
    state.games.length === rules.best_of &&
    game[side] === Math.floor((goal + 1) / 2) &&
    game[other(side)] < game[side]
  ) {
    state.ends += 1;
  }
  if (!wins(rules, goal, game[side], game[other(side)])) return;
  game.winner = side;
  state.won[side] += 1;
  if (state.won[side] === needed(rules)) {
    finish(state, side, 'normal');
    return;
  }
  state.games.push(newGame());
  state.fresh = true;
  state.ends += 1;
  // Badminton: the winner serves next. The others take turns to serve first.
  newGameServer(rules, state, sport === 'badminton' ? side : other(state.first_server ?? side));
}

export function apply(
  rules: RallyRules,
  sport: RallySport,
  state: RallyState,
  event: RallyEvent,
): void {
  if (event.kind === 'serve') {
    if (!state.fresh) {
      throw new SportError('game_started', 'This game has started: undo back to its start.');
    }
    state.phase = 'playing';
    newGameServer(rules, state, event.side);
  } else {
    if (state.phase === 'ready') throw new SportError('no_server', 'Pick who serves first.');
    rally(rules, sport, state, event.side);
  }
  outlook(rules, sport, state);
}

/** A finished match has nothing coming next. */
export function tidy(state: RallyState): RallyState {
  if (state.phase === 'done') {
    state.game_point = [];
    state.match_point = [];
    state.server = null;
    state.server_no = null;
    state.serve_from = null;
  }
  return state;
}
