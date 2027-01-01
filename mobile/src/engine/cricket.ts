// Cricket, the whole match: the phone's copy of scoring/engine.py (strict mode only), with
// the result and dismissal wording from scoring/result.py and scoring/scorecard.py.
//
// Players are places in the batting order, "a1" to "b11", so a match can be scored before
// the server has given anyone an id.

import { other, SportError, type Side } from './base.ts';

export type Player = string;
export type Extra = 'none' | 'wide' | 'no_ball' | 'bye' | 'leg_bye';
export type WicketKind =
  | 'bowled'
  | 'caught'
  | 'lbw'
  | 'run_out'
  | 'stumped'
  | 'hit_wicket'
  | 'obstructing_field'
  | 'hit_ball_twice'
  | 'timed_out'
  | 'retired_hurt'
  | 'retired_not_out'
  | 'retired_out';
export type End = 'striker' | 'non_striker';

export type CricketRules = {
  overs_per_innings: number;
  players_per_side: number;
  balls_per_over: number;
  max_overs_per_bowler: number | null;
  allow_consecutive_overs: boolean;
  wide_runs: number;
  wide_rebowl: boolean;
  no_ball_runs: number;
  no_ball_rebowl: boolean;
  free_hit: boolean;
  last_batter_bats_alone: boolean;
  retire_at_runs: number | null;
  retired_may_return: boolean;
  tie_handling: 'super_over' | 'shared' | 'bowl_out';
  super_over_overs: number;
  super_over_wickets: number;
  ball_type: 'tennis' | 'leather' | 'tape';
};

export const DEFAULT_RULES: CricketRules = {
  overs_per_innings: 6,
  players_per_side: 7,
  balls_per_over: 6,
  max_overs_per_bowler: null,
  allow_consecutive_overs: false,
  wide_runs: 1,
  wide_rebowl: true,
  no_ball_runs: 1,
  no_ball_rebowl: true,
  free_hit: true,
  last_batter_bats_alone: false,
  retire_at_runs: null,
  retired_may_return: true,
  tie_handling: 'super_over',
  super_over_overs: 1,
  super_over_wickets: 2,
  ball_type: 'tennis',
};

export type Wicket = {
  kind: WicketKind;
  player_out: Player;
  fielders: Player[];
  end?: End | null;
};

export type BallEvent = {
  kind: 'delivery' | 'retirement' | 'timed_out' | 'penalty';
  striker: Player | null;
  non_striker: Player | null;
  bowler: Player | null;
  runs: number;
  boundary: boolean;
  extra: Extra;
  extra_runs: number;
  no_ball_extra: 'bye' | 'leg_bye';
  wicket: Wicket | null;
  penalty_runs: number;
  penalty_to: 'batting' | 'fielding';
  bowler_replaced: boolean;
};

/** A plain dot ball, to spread over. */
export const DOT: BallEvent = {
  kind: 'delivery',
  striker: null,
  non_striker: null,
  bowler: null,
  runs: 0,
  boundary: false,
  extra: 'none',
  extra_runs: 0,
  no_ball_extra: 'bye',
  wicket: null,
  penalty_runs: 0,
  penalty_to: 'batting',
  bowler_replaced: false,
};

export type BatterLine = {
  player: Player;
  runs: number;
  balls: number;
  fours: number;
  sixes: number;
  status: 'batting' | 'out' | 'retired';
  wicket: Wicket | null;
  bowler: Player | null;
  retired_by_rule: boolean;
  returned: boolean;
};
export type BowlerLine = {
  player: Player;
  legal_balls: number;
  runs: number;
  wickets: number;
  dots: number;
  wides: number;
  no_balls: number;
  maidens: number;
};
export type Tone = 'dot' | 'run' | 'boundary' | 'wicket' | 'extra';
export type Delivery = {
  over: number;
  ball: number;
  legal: boolean;
  mark: string;
  tone: Tone;
  score: number;
  wickets: number;
  striker: Player;
  bowler: Player;
};
export type Innings = {
  number: number;
  batting: Side;
  super_over: boolean;
  max_legal_balls: number;
  max_wickets: number | null;
  target: number | null;
  runs: number;
  wickets: number;
  legal_balls: number;
  extras: { wides: number; no_balls: number; byes: number; leg_byes: number; penalties: number };
  batters: BatterLine[];
  bowlers: BowlerLine[];
  striker: Player | null;
  non_striker: Player | null;
  alone: boolean;
  current_bowler: Player | null;
  over_bowlers: Player[];
  barred_bowlers: Player[];
  /** Runs charged to the bowler in the over being bowled. */
  over_charged: number;
  overs: number;
  balls_this_over: number;
  deliveries_this_over: number;
  free_hit: boolean;
  complete: boolean;
  end_reason: 'all_out' | 'overs_complete' | 'target_reached' | null;
  fall_of_wickets: { number: number; runs: number; player: Player; legal_balls: number }[];
  deliveries: Delivery[];
};
export type CricketState = {
  innings: Innings[];
  finished: boolean;
  pending_penalties: Record<Side, number>;
};

/** What a match is before its first ball. */
export type Setup = {
  rules: CricketRules;
  /** How many are playing on each side. */
  size: Record<Side, number>;
  batting_first: Side;
};

const STRIKER_ONLY: WicketKind[] = [
  'bowled',
  'caught',
  'lbw',
  'stumped',
  'hit_wicket',
  'hit_ball_twice',
];
const OFF_WIDE: WicketKind[] = ['stumped', 'run_out', 'hit_wicket', 'obstructing_field'];
const OFF_NO_BALL: WicketKind[] = ['run_out', 'obstructing_field', 'hit_ball_twice'];
const RUNS_MAY_COUNT: WicketKind[] = ['run_out', 'obstructing_field'];
const CREDITED: WicketKind[] = ['bowled', 'caught', 'lbw', 'stumped', 'hit_wicket'];
const RETIREMENTS: WicketKind[] = ['retired_hurt', 'retired_not_out', 'retired_out'];
const NOT_A_WICKET: WicketKind[] = ['retired_hurt', 'retired_not_out'];
const MAX_RUNS = 7;

export const lineup = (setup: Setup, side: Side): Player[] =>
  Array.from({ length: setup.size[side] }, (_, i) => `${side}${i + 1}`);

export const current = (state: CricketState): Innings => state.innings[state.innings.length - 1];

const batterOf = (inn: Innings, p: Player | null) => inn.batters.find((b) => b.player === p);

function bowlerOf(inn: Innings, p: Player): BowlerLine {
  let line = inn.bowlers.find((b) => b.player === p);
  if (!line) {
    line = {
      player: p,
      legal_balls: 0,
      runs: 0,
      wickets: 0,
      dots: 0,
      wides: 0,
      no_balls: 0,
      maidens: 0,
    };
    inn.bowlers.push(line);
  }
  return line;
}

const vacancies = (inn: Innings) =>
  Number(inn.striker === null) + Number(inn.non_striker === null && !inn.alone);

/** Batters who could walk in now: never batted, then retirees allowed back. */
export function availableBatters(setup: Setup, inn: Innings): Player[] {
  const fresh = lineup(setup, inn.batting).filter((p) => !batterOf(inn, p));
  if (!setup.rules.retired_may_return) return fresh;
  const back = inn.batters.filter(
    (b) =>
      b.status === 'retired' &&
      b.player !== inn.striker &&
      b.player !== inn.non_striker &&
      (!b.retired_by_rule || fresh.length === 0),
  );
  return [...fresh, ...back.map((b) => b.player)];
}

/** Who may bowl a new over. If the laws leave nobody, relax the quota, then the rest. */
export function eligibleBowlers(setup: Setup, inn: Innings): Player[] {
  const { rules } = setup;
  const all = lineup(setup, other(inn.batting));
  const rested = all.filter((p) => !inn.barred_bowlers.includes(p));
  const quota = inn.super_over ? null : rules.max_overs_per_bowler;
  const strict = rested.filter((p) => {
    if (quota === null) return true;
    const bowled = inn.bowlers.find((b) => b.player === p)?.legal_balls ?? 0;
    return bowled + rules.balls_per_over <= quota * rules.balls_per_over;
  });
  if (strict.length) return strict;
  return rested.length ? rested : all;
}

// --- Is this ball allowed? -------------------------------------------------------------------

const no = (code: string, message: string) => new SportError(code, message);

function checkCrease(setup: Setup, inn: Innings, ev: BallEvent): void {
  const available = availableBatters(setup, inn);
  if (inn.alone) {
    if (ev.non_striker !== null) {
      throw no('crease_mismatch', 'Only one batter is left; they bat alone.');
    }
    if (inn.striker !== null && ev.striker !== inn.striker) {
      throw no('crease_mismatch', 'The last batter must face.');
    }
    if (inn.striker === null && !available.includes(ev.striker!)) {
      throw no('batter_not_available', "That batter can't bat now.");
    }
    return;
  }
  if (ev.non_striker === null) throw no('crease_mismatch', 'Choose the non-striker.');
  const given = [ev.striker, ev.non_striker];
  const there = [inn.striker, inn.non_striker].filter((p) => p !== null);
  if (there.some((p) => !given.includes(p))) {
    throw no('crease_mismatch', 'Someone still batting has been left out.');
  }
  const batting = lineup(setup, inn.batting);
  for (const p of given) {
    if (!there.includes(p!) && batting.includes(p!) && !available.includes(p!)) {
      throw no('batter_not_available', "That batter can't bat now.");
    }
  }
}

function checkBowler(setup: Setup, inn: Innings, ev: BallEvent): void {
  const all = lineup(setup, other(inn.batting));
  const b = ev.bowler!;
  if (!all.includes(b)) throw no('not_in_bowling_xi', "That bowler isn't in the fielding side.");
  if (inn.deliveries_this_over > 0) {
    if (b === inn.current_bowler) return;
    if (!ev.bowler_replaced) {
      throw no('bowler_mid_over', 'Someone else is bowling this over.');
    }
    const others = all.filter((p) => p !== inn.current_bowler);
    const rested = others.filter((p) => !inn.barred_bowlers.includes(p));
    if (!(rested.length ? rested : others).includes(b)) {
      throw no('bowler_consecutive_overs', 'They bowled the last over.');
    }
    return;
  }
  if (eligibleBowlers(setup, inn).includes(b)) return;
  if (inn.barred_bowlers.includes(b)) {
    throw no('bowler_consecutive_overs', 'They bowled the last over.');
  }
  throw no('bowler_quota', 'They have bowled all their overs.');
}

function checkRuns(ev: BallEvent): void {
  const ok = (n: number) => Number.isInteger(n) && n >= 0 && n <= MAX_RUNS;
  if (!ok(ev.runs) || !ok(ev.extra_runs)) {
    throw no('invalid_runs', `Runs must be between 0 and ${MAX_RUNS}.`);
  }
  const { extra } = ev;
  if (extra === 'none' && ev.extra_runs) throw no('invalid_extra', 'Which kind of extra?');
  if (extra !== 'none' && extra !== 'no_ball' && ev.runs) {
    throw no('invalid_runs', "Runs off the bat don't go with that extra.");
  }
  if ((extra === 'bye' || extra === 'leg_bye') && !ev.extra_runs) {
    throw no('invalid_extra', 'A bye or leg-bye needs at least one run.');
  }
  if (extra === 'no_ball' && ev.runs && ev.extra_runs) {
    throw no('invalid_runs', 'On a no-ball, record runs off the bat or byes, not both.');
  }
  if (ev.boundary) {
    const running = ev.runs || ev.extra_runs;
    if (!(running === 4 || (running === 6 && ev.runs > 0))) {
      throw no('invalid_boundary', 'A boundary is 4 or 6 off the bat, or 4 extras.');
    }
  }
}

function checkWicket(setup: Setup, inn: Innings, ev: BallEvent, w: Wicket): void {
  const { kind } = w;
  const label = kind.replaceAll('_', ' ');
  if (RETIREMENTS.includes(kind) || kind === 'timed_out') {
    throw no('wicket_not_allowed', `Record ${label} on its own, not as part of a ball.`);
  }
  if (ev.extra === 'wide' && !OFF_WIDE.includes(kind)) {
    throw no('wicket_not_allowed', `A batter can't be out ${label} off a wide.`);
  }
  if (ev.extra === 'no_ball' && !OFF_NO_BALL.includes(kind)) {
    throw no('wicket_not_allowed', `A batter can't be out ${label} off a no-ball.`);
  }
  if (ev.extra !== 'no_ball' && inn.free_hit && !OFF_NO_BALL.includes(kind)) {
    throw no('wicket_not_allowed', `A batter can't be out ${label} on a free hit.`);
  }
  if (STRIKER_ONLY.includes(kind) && w.player_out !== ev.striker) {
    throw no('wicket_wrong_batter', `Only the striker can be out ${label}.`);
  }
  if (w.player_out !== ev.striker && w.player_out !== ev.non_striker) {
    throw no('wicket_wrong_batter', "That batter isn't at the crease.");
  }
  if (!RUNS_MAY_COUNT.includes(kind) && (ev.runs || ev.extra_runs || ev.boundary)) {
    throw no('wicket_with_runs', `No runs can be scored when out ${label}.`);
  }
  if ((kind === 'caught' || kind === 'stumped') && !w.fielders.length) {
    throw no('fielder_required', kind === 'caught' ? 'Who took the catch?' : 'Who stumped them?');
  }
  const fielding = lineup(setup, other(inn.batting));
  if (w.fielders.some((f) => !fielding.includes(f))) {
    throw no('fielder_not_in_xi', "That fielder isn't in the fielding side.");
  }
}

function check(setup: Setup, state: CricketState, ev: BallEvent): void {
  if (state.finished) throw no('match_complete', 'The match is over.');
  const inn = current(state);
  if (ev.kind === 'penalty') {
    if (!(ev.penalty_runs > 0)) throw no('invalid_penalty', 'How many penalty runs?');
    return;
  }
  if (ev.kind === 'retirement') {
    const w = ev.wicket;
    if (!w || !RETIREMENTS.includes(w.kind)) throw no('invalid_retirement', 'Why are they off?');
    if (w.player_out !== inn.striker && w.player_out !== inn.non_striker) {
      throw no('invalid_retirement', "They aren't batting.");
    }
    return;
  }
  if (ev.kind === 'timed_out') {
    const w = ev.wicket;
    if (!w || w.kind !== 'timed_out' || !vacancies(inn)) {
      throw no('invalid_timed_out', 'Nobody can be timed out now.');
    }
    if (!availableBatters(setup, inn).includes(w.player_out)) {
      throw no('invalid_timed_out', "They aren't the next batter.");
    }
    return;
  }
  if (ev.striker === null || ev.bowler === null) {
    throw no('missing_player', 'Choose the striker and the bowler.');
  }
  if (ev.striker === ev.non_striker) throw no('same_batter', 'Pick two different batters.');
  const batting = lineup(setup, inn.batting);
  for (const p of [ev.striker, ev.non_striker]) {
    if (p !== null && !batting.includes(p)) {
      throw no('not_in_batting_xi', "That batter isn't in the batting side.");
    }
  }
  checkCrease(setup, inn, ev);
  checkBowler(setup, inn, ev);
  checkRuns(ev);
  if (ev.wicket) checkWicket(setup, inn, ev, ev.wicket);
  if (ev.penalty_runs) throw no('invalid_penalty', 'Record penalty runs on their own.');
}

// --- Applying it -----------------------------------------------------------------------------

/** "4", "1wd", "nb6", "2b", "W", "1+W" */
export function ballMark(ev: BallEvent, rules: CricketRules): string {
  let base: string;
  if (ev.extra === 'wide') base = `${rules.wide_runs + ev.extra_runs}wd`;
  else if (ev.extra === 'no_ball') {
    if (ev.runs) base = `nb${ev.runs}`;
    else if (ev.extra_runs) base = `nb${ev.extra_runs}${ev.no_ball_extra === 'bye' ? 'b' : 'lb'}`;
    else base = 'nb';
  } else if (ev.extra === 'bye') base = `${ev.extra_runs}b`;
  else if (ev.extra === 'leg_bye') base = `${ev.extra_runs}lb`;
  else base = String(ev.runs);
  if (!ev.wicket) return base;
  return base === '0' ? 'W' : `${base}+W`;
}

function swapEnds(inn: Innings): void {
  [inn.striker, inn.non_striker] = [inn.non_striker, inn.striker];
}

function placeBatters(inn: Innings, ev: BallEvent): void {
  for (const p of [ev.striker, ev.non_striker]) {
    if (p === null) continue;
    const line = batterOf(inn, p);
    if (!line) {
      inn.batters.push({
        player: p,
        runs: 0,
        balls: 0,
        fours: 0,
        sixes: 0,
        status: 'batting',
        wicket: null,
        bowler: null,
        retired_by_rule: false,
        returned: false,
      });
    } else if (line.status !== 'batting') {
      line.returned = line.status === 'retired';
      line.status = 'batting';
      line.wicket = null;
    }
  }
  inn.striker = ev.striker;
  inn.non_striker = ev.non_striker;
  inn.alone = ev.non_striker === null;
}

function dismiss(inn: Innings, w: Wicket, bowler: Player | null): void {
  let line = batterOf(inn, w.player_out);
  if (!line) {
    // Timed out: never reached the crease.
    line = {
      player: w.player_out,
      runs: 0,
      balls: 0,
      fours: 0,
      sixes: 0,
      status: 'out',
      wicket: null,
      bowler: null,
      retired_by_rule: false,
      returned: false,
    };
    inn.batters.push(line);
  }
  const counts = !NOT_A_WICKET.includes(w.kind);
  line.status = counts ? 'out' : 'retired';
  line.wicket = w;
  if (CREDITED.includes(w.kind) && bowler !== null) {
    line.bowler = bowler;
    bowlerOf(inn, bowler).wickets += 1;
  }
  if (counts) {
    inn.wickets += 1;
    inn.fall_of_wickets.push({
      number: inn.wickets,
      runs: inn.runs,
      player: w.player_out,
      legal_balls: inn.legal_balls,
    });
  }
  if (inn.striker === w.player_out) inn.striker = null;
  else if (inn.non_striker === w.player_out) inn.non_striker = null;
}

function applyRetireRule(setup: Setup, inn: Innings): void {
  const limit = setup.rules.retire_at_runs;
  if (limit === null || (inn.target !== null && inn.runs >= inn.target)) return;
  for (const p of [inn.striker, inn.non_striker]) {
    if (p === null) continue;
    const line = batterOf(inn, p)!;
    if (line.runs >= limit && !line.returned && availableBatters(setup, inn).length) {
      line.retired_by_rule = true;
      dismiss(inn, { kind: 'retired_not_out', player_out: p, fielders: [], end: null }, null);
    }
  }
}

/** After a departure: carry on, bat alone, or all out. True when all out. */
function allOut(setup: Setup, inn: Innings): boolean {
  if (inn.max_wickets !== null && inn.wickets >= inn.max_wickets) return true;
  const need = vacancies(inn);
  if (need === 0) return false;
  const available = availableBatters(setup, inn);
  if (available.length >= need) return false;
  const left = [inn.striker, inn.non_striker].filter((p) => p !== null);
  if (setup.rules.last_batter_bats_alone && left.length + available.length === 1) {
    inn.striker = left[0] ?? null;
    inn.non_striker = null;
    inn.alone = true;
    return false;
  }
  return true;
}

function toneOf(ev: BallEvent, legal: boolean, total: number): Tone {
  if (ev.wicket) return 'wicket';
  if (ev.boundary) return 'boundary';
  if (!legal || ev.extra !== 'none') return 'extra';
  return total === 0 ? 'dot' : 'run';
}

function deliver(setup: Setup, inn: Innings, ev: BallEvent): boolean {
  const { rules } = setup;
  const striker = ev.striker!;
  const bowlerRef = ev.bowler!;
  placeBatters(inn, ev);
  if (inn.deliveries_this_over === 0) {
    inn.over_bowlers = [bowlerRef];
    inn.over_charged = 0;
    inn.overs += 1;
  } else if (!inn.over_bowlers.includes(bowlerRef)) {
    inn.over_bowlers.push(bowlerRef);
  }
  inn.current_bowler = bowlerRef;
  const bowler = bowlerOf(inn, bowlerRef);

  const wasFreeHit = inn.free_hit;
  const wide = ev.extra === 'wide';
  const noBall = ev.extra === 'no_ball';
  const legal = !((wide && rules.wide_rebowl) || (noBall && rules.no_ball_rebowl));
  const bat = wide ? 0 : ev.runs;
  const wides = wide ? rules.wide_runs + ev.extra_runs : 0;
  const noBalls = noBall ? rules.no_ball_runs : 0;
  const byeKind = noBall ? ev.no_ball_extra : ev.extra;
  const byes = byeKind === 'bye' ? ev.extra_runs : 0;
  const legByes = byeKind === 'leg_bye' ? ev.extra_runs : 0;
  const total = bat + wides + noBalls + byes + legByes;
  const charged = bat + wides + noBalls;

  inn.runs += total;
  inn.extras.wides += wides;
  inn.extras.no_balls += noBalls;
  inn.extras.byes += byes;
  inn.extras.leg_byes += legByes;

  const line = batterOf(inn, striker)!;
  line.runs += bat;
  if (!wide) line.balls += 1;
  if (ev.boundary && bat === 4) line.fours += 1;
  if (ev.boundary && bat === 6) line.sixes += 1;

  bowler.runs += charged;
  if (wide) bowler.wides += 1;
  if (noBall) bowler.no_balls += 1;
  if (legal) {
    bowler.legal_balls += 1;
    if (charged === 0) bowler.dots += 1;
    inn.legal_balls += 1;
    inn.balls_this_over += 1;
  }
  inn.deliveries_this_over += 1;
  inn.over_charged += charged;

  const crossings = ev.boundary ? 0 : bat + ev.extra_runs;
  if (crossings % 2 && !inn.alone) swapEnds(inn);

  if (ev.wicket) {
    const w = ev.wicket;
    // Put a run-out batter at the end where the wicket was broken.
    if (
      (w.end === 'striker' && inn.non_striker === w.player_out) ||
      (w.end === 'non_striker' && inn.striker === w.player_out)
    ) {
      swapEnds(inn);
    }
    dismiss(inn, w, bowlerRef);
  }
  inn.free_hit = rules.free_hit && (noBall || (wasFreeHit && wide));
  applyRetireRule(setup, inn);
  const out = allOut(setup, inn);

  inn.deliveries.push({
    over: inn.overs - 1,
    ball: inn.balls_this_over,
    legal,
    mark: ballMark(ev, rules),
    tone: toneOf(ev, legal, total),
    score: inn.runs,
    wickets: inn.wickets,
    striker,
    bowler: bowlerRef,
  });

  if (legal && inn.balls_this_over === rules.balls_per_over) {
    if (inn.over_bowlers.length === 1 && inn.over_charged === 0) bowler.maidens += 1;
    inn.barred_bowlers = rules.allow_consecutive_overs ? [] : [...inn.over_bowlers];
    inn.balls_this_over = 0;
    inn.deliveries_this_over = 0;
    inn.over_bowlers = [];
    inn.current_bowler = null;
    if (!inn.alone) swapEnds(inn);
  }
  return out;
}

function penalty(state: CricketState, inn: Innings, ev: BallEvent): void {
  const runs = ev.penalty_runs;
  if (ev.penalty_to === 'batting') {
    inn.runs += runs;
    inn.extras.penalties += runs;
  } else if (inn.number % 2 === 0) {
    // The fielding side batted first in this pair.
    const first = state.innings[inn.number - 2];
    first.runs += runs;
    first.extras.penalties += runs;
    inn.target = first.runs + 1;
  } else {
    state.pending_penalties[other(inn.batting)] += runs;
  }
}

function openInnings(
  setup: Setup,
  state: CricketState,
  batting: Side,
  target: number | null,
  superOver: boolean,
): void {
  const { rules } = setup;
  const overs = superOver ? rules.super_over_overs : rules.overs_per_innings;
  const pending = state.pending_penalties[batting];
  state.pending_penalties[batting] = 0;
  state.innings.push({
    number: state.innings.length + 1,
    batting,
    super_over: superOver,
    max_legal_balls: overs * rules.balls_per_over,
    max_wickets: superOver ? rules.super_over_wickets : null,
    target,
    runs: pending,
    wickets: 0,
    legal_balls: 0,
    extras: { wides: 0, no_balls: 0, byes: 0, leg_byes: 0, penalties: pending },
    batters: [],
    bowlers: [],
    striker: null,
    non_striker: null,
    alone: false,
    current_bowler: null,
    over_bowlers: [],
    barred_bowlers: [],
    over_charged: 0,
    overs: 0,
    balls_this_over: 0,
    deliveries_this_over: 0,
    free_hit: false,
    complete: false,
    end_reason: null,
    fall_of_wickets: [],
    deliveries: [],
  });
}

function settle(setup: Setup, state: CricketState, out: boolean): void {
  const inn = current(state);
  if (inn.target !== null && inn.runs >= inn.target) inn.end_reason = 'target_reached';
  else if (out) inn.end_reason = 'all_out';
  else if (inn.legal_balls >= inn.max_legal_balls) inn.end_reason = 'overs_complete';
  else return;
  inn.complete = true;
  inn.free_hit = false;
  if (inn.number % 2 === 1) {
    openInnings(setup, state, other(inn.batting), inn.runs + 1, inn.super_over);
    settle(setup, state, false); // penalty runs carried in can reach the target already
    return;
  }
  const first = state.innings[inn.number - 2];
  if (inn.runs === first.runs && setup.rules.tie_handling === 'super_over') {
    openInnings(setup, state, inn.batting, null, true); // whoever batted second bats first
    return;
  }
  state.finished = true;
}

/** The match after `events`. Throws SportError at the first one the laws don't allow. */
export function replay(setup: Setup, events: readonly BallEvent[]): CricketState {
  const state: CricketState = {
    innings: [],
    finished: false,
    pending_penalties: { a: 0, b: 0 },
  };
  openInnings(setup, state, setup.batting_first, null, false);
  for (const ev of events) {
    check(setup, state, ev);
    const inn = current(state);
    let out = false;
    if (ev.kind === 'delivery') out = deliver(setup, inn, ev);
    else if (ev.kind === 'penalty') penalty(state, inn, ev);
    else {
      dismiss(inn, ev.wicket!, null);
      out = allOut(setup, inn);
    }
    settle(setup, state, out);
  }
  return state;
}

// --- Words -----------------------------------------------------------------------------------

/** 33 balls -> "5.3"; 36 -> "6" */
export function oversText(balls: number, perOver = 6): string {
  const rest = balls % perOver;
  const overs = Math.floor(balls / perOver);
  return rest ? `${overs}.${rest}` : String(overs);
}

/** Something that ends a match without a ball: a bowl-out, or calling it off. */
export type Close = { kind: 'bowl_out'; side: Side } | { kind: 'abandon' } | null;

export type Result = {
  kind: 'in_progress' | 'win' | 'tie' | 'no_result' | 'awaiting_bowl_out';
  winner: Side | null;
  text: string;
};

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`;

export function result(
  setup: Setup,
  state: CricketState,
  names: Record<Side, string>,
  close: Close = null,
): Result {
  const abandoned = close?.kind === 'abandon';
  const won = (winner: Side, how: string): Result => ({
    kind: 'win',
    winner,
    text: `${names[winner]} won ${how}`,
  });
  const none = (kind: Result['kind'], text: string): Result => ({ kind, winner: null, text });
  const [first, second] = state.innings.filter((i) => !i.super_over);
  if (!second?.complete) {
    return abandoned ? none('no_result', 'No result') : none('in_progress', '');
  }
  if (second.runs < first.runs) {
    return won(first.batting, `by ${plural(first.runs - second.runs, 'run')}`);
  }
  if (second.runs > first.runs) {
    const capacity = setup.size[second.batting] - (setup.rules.last_batter_bats_alone ? 0 : 1);
    const left = second.max_legal_balls - second.legal_balls;
    const spare = left ? ` (${plural(left, 'ball')} left)` : '';
    return won(second.batting, `by ${plural(capacity - second.wickets, 'wicket')}${spare}`);
  }
  if (setup.rules.tie_handling === 'shared') return none('tie', 'Match tied');
  if (setup.rules.tie_handling === 'bowl_out') {
    if (close?.kind === 'bowl_out') return won(close.side, 'the bowl-out');
    if (abandoned) return none('tie', 'Match tied');
    return none('awaiting_bowl_out', 'Match tied; a bowl-out will decide it');
  }
  const extra = state.innings.filter((i) => i.super_over);
  for (let i = 0; i + 1 < extra.length; i += 2) {
    const [a, b] = [extra[i], extra[i + 1]];
    if (!b.complete) break;
    if (a.runs !== b.runs) return won((a.runs > b.runs ? a : b).batting, 'the super over');
  }
  return abandoned ? none('tie', 'Match tied') : none('in_progress', '');
}

const PLAIN: Partial<Record<WicketKind, string>> = {
  obstructing_field: 'obstructing the field',
  hit_ball_twice: 'hit the ball twice',
  timed_out: 'timed out',
  retired_hurt: 'retired hurt',
  retired_not_out: 'retired not out',
  retired_out: 'retired out',
};

export function dismissal(line: BatterLine, name: (p: Player) => string): string {
  const w = line.wicket;
  if (!w) return line.status === 'batting' ? 'not out' : '';
  const bowler = line.bowler ? name(line.bowler) : '';
  const fielder = w.fielders.length ? name(w.fielders[0]) : '';
  switch (w.kind) {
    case 'bowled':
      return `b ${bowler}`;
    case 'lbw':
      return `lbw b ${bowler}`;
    case 'hit_wicket':
      return `hit wicket b ${bowler}`;
    case 'stumped':
      return `st ${fielder} b ${bowler}`;
    case 'caught':
      return w.fielders[0] === line.bowler ? `c & b ${bowler}` : `c ${fielder} b ${bowler}`;
    case 'run_out':
      return w.fielders.length ? `run out (${w.fielders.map(name).join('/')})` : 'run out';
    default:
      return PLAIN[w.kind] ?? '';
  }
}
