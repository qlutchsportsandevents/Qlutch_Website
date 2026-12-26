// Shared by the engines. These are the phone's copies of `sports/*.py` and
// `scoring/engine.py`; tests/ checks them against matches the Python ones played.
// Names inside states are snake_case because the server uses the same JSON.

export type Side = 'a' | 'b';
export const SIDES: readonly Side[] = ['a', 'b'];

export class SportError extends Error {
  code: string;
  constructor(code: string, message: string) {
    super(message);
    this.name = 'SportError';
    this.code = code;
  }
}

export const other = (side: Side): Side => (side === 'a' ? 'b' : 'a');

export const whole = (value: unknown, low: number, high: number): value is number =>
  typeof value === 'number' && Number.isInteger(value) && value >= low && value <= high;

// Never part of a name: control characters, half an emoji, and marks that turn text around.
const JUNK = /[\u0000-\u001f\u007f-\u009f\ud800-\udfff\u202a-\u202e\u2066-\u2069]/gu;

/** A name as it's kept, or "" if there isn't one. The limit never cuts an emoji in half. */
export const cleanName = (value: unknown, limit: number): string =>
  typeof value === 'string'
    ? Array.from(value.replace(JUNK, '').trim()).slice(0, limit).join('').trimEnd()
    : '';

/** The endings any sport can have. */
export type Ending =
  | 'normal'
  | 'extra_time'
  | 'penalties'
  | 'retired'
  | 'walkover'
  | 'abandoned';

export type Finishable = { phase: string; winner: Side | null; how: Ending | null };

export function finish(state: Finishable, winner: Side | null, how: Ending): void {
  state.phase = 'done';
  state.winner = winner;
  state.how = how;
}
