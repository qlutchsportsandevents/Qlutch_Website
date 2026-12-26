/** What a stored match looks like now, worked out from its events by the engines. */
import { SportError } from "@/engine/base";
import * as cricket from "@/engine/cricket";
import { cleanRules, replay, type SportEvent, type SportId, type State } from "@/engine/sport";
import { resultText, scoreText } from "@/engine/words";

import { now } from "./clock";
import type { StoredMatch } from "./matches";

export type CricketView = {
  setup: cricket.Setup;
  state: cricket.CricketState;
  result: cricket.Result;
};

function once<T>(work: (m: StoredMatch) => T): (m: StoredMatch) => T {
  const seen = new WeakMap<StoredMatch, T>();
  return (m) => {
    if (!seen.has(m)) seen.set(m, work(m));
    return seen.get(m)!;
  };
}

export function cricketSetup(m: StoredMatch): cricket.Setup {
  const toss = m.toss ?? { side: "a", decision: "bat" };
  const size = { a: m.players.a.length, b: m.players.b.length };
  return {
    rules: { ...cricket.DEFAULT_RULES, ...m.rules, players_per_side: Math.max(size.a, size.b) },
    size,
    batting_first: (toss.decision === "bat") === (toss.side === "a") ? "a" : "b",
  };
}

export const cricketView = once((m): CricketView => {
  const setup = cricketSetup(m);
  const state = cricket.replay(setup, m.events as cricket.BallEvent[]);
  return { setup, state, result: cricket.result(setup, state, m.names, m.close) };
});

export const sportState = once(
  (m): State => replay(m.sport as SportId, m.rules, m.events as SportEvent[]),
);

export const sportRules = <S extends SportId>(m: StoredMatch, sport: S) =>
  cleanRules(sport, m.rules);

/** Why `event` can't happen now, or null if it can. */
export function refusal(m: StoredMatch, event: cricket.BallEvent | SportEvent): string | null {
  try {
    const events = [...m.events, event];
    if (m.sport === "cricket") cricket.replay(cricketSetup(m), events as cricket.BallEvent[]);
    else replay(m.sport, m.rules, events);
    return null;
  } catch (error) {
    if (error instanceof SportError) return error.message;
    throw error;
  }
}

export type Summary = { status: "new" | "live" | "done"; line: string };

/** One line for a list: the result, or the score so far. */
export const summary = once((m): Summary => {
  try {
    if (m.sport === "cricket") {
      if (!m.toss) return { status: "new", line: "Toss to come" };
      const { state, result } = cricketView(m);
      if (result.text && result.kind !== "awaiting_bowl_out") {
        return { status: "done", line: result.text };
      }
      if (!m.events.length) return { status: "new", line: "Not started" };
      const line = state.innings
        .filter((inn) => inn.batters.length > 0)
        .map((inn) => {
          const overs = cricket.oversText(inn.legal_balls, ballsPerOver(m));
          return `${m.names[inn.batting]} ${inn.runs}/${inn.wickets} (${overs})`;
        })
        .join(" · ");
      return { status: "live", line };
    }
    const state = sportState(m);
    const result = resultText(m.sport, state, m.names);
    if (result) return { status: "done", line: result };
    if (state.phase === "ready") return { status: "new", line: "Not started" };
    return { status: "live", line: scoreText(m.sport, state) || "0-0" };
  } catch (error) {
    console.warn(`Couldn’t read match ${m.id}`, error);
    return { status: "live", line: "Update the app to open this match" };
  }
});

const TODAY_MS = 18 * 60 * 60 * 1000;

/** Being played, as far as this phone knows. */
export const inProgress = (m: StoredMatch): boolean =>
  summary(m).status === "live" && now() - m.updated_at < TODAY_MS;

const ballsPerOver = (m: StoredMatch) => cricketSetup(m).rules.balls_per_over;
