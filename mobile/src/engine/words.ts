// Scores and results in words: the phone's copy of sports/words.py.

import { other, type Side } from './base.ts';
import { scored, type FootballState } from './football.ts';
import type { RallyState } from './rally.ts';
import type { SportId, State } from './sport.ts';

export const isFootball = (sport: SportId, _state: State): _state is FootballState =>
  sport === 'football';

/** '21-17, 15-21, 21-19' or '2-1', side A first. */
export function scoreText(sport: SportId, state: State): string {
  if (isFootball(sport, state)) return `${state.score.a}-${state.score.b}`;
  return (state as RallyState).games
    .filter((g) => g.winner || g.a || g.b)
    .map((g) => `${g.a}-${g.b}`)
    .join(', ');
}

/** One line for a finished match, the winner's figure first. '' while it's on. */
export function resultText(sport: SportId, state: State, names: Record<Side, string>): string {
  const { how, winner } = state;
  if (how === null) return '';
  if (how === 'abandoned') return 'No result';
  if (winner === null) return `Match drawn ${scoreText(sport, state)}`;
  const loser = other(winner);
  const name = names[winner];
  if (how === 'walkover') return `${name} won by walkover`;
  if (how === 'retired') return `${name} won, ${names[loser]} retired`;
  if (isFootball(sport, state)) {
    if (how === 'penalties') {
      return `${name} won ${scored(state.kicks[winner])}-${scored(state.kicks[loser])} on penalties`;
    }
    const after = how === 'extra_time' ? ' after extra time' : '';
    return `${name} won ${state.score[winner]}-${state.score[loser]}${after}`;
  }
  const rally = state as RallyState;
  if (rally.games.length === 1) {
    return `${name} won ${rally.games[0][winner]}-${rally.games[0][loser]}`;
  }
  return `${name} won ${rally.won[winner]}-${rally.won[loser]}`;
}
