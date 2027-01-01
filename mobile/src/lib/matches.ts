/** Matches on this phone. The phone's copy is the one being scored: every tap is saved here
 * first, and sending it to the server (sync.ts) happens afterwards, whenever there's signal. */
import * as Crypto from "expo-crypto";

import type { Side } from "@/engine/base";
import type { BallEvent, Close, CricketRules } from "@/engine/cricket";
import type { SportEvent, SportId } from "@/engine/sport";

import { kv } from "./kv";
import { Store, useStore } from "./store";

export type AnySport = SportId | "cricket";
export type Person = { id: number; name: string };
export type LoggedEvent = { id: string } & (BallEvent | SportEvent);
export type Toss = { side: Side; decision: "bat" | "bowl" };
type PerSide<T> = Record<Side, T>;

/** A match as GET /api/v1/matches/<id>/ sends it. */
export type ServerMatch = {
  id: number;
  sport: AnySport;
  quick: boolean;
  tournament: string | null;
  number: number | null;
  status: string;
  result_text: string;
  scheduled_at: string | null;
  updated_at: string;
  share_url: string | null;
} & PerSide<{ name: string; players?: string[]; pool?: Person[]; picked?: number[] }>;
export type FullServerMatch = ServerMatch & {
  rules: object;
  toss?: Toss | null;
  events: LoggedEvent[];
  close: Close;
};

export type Problem =
  /** Somebody else scored it too: their copy, to choose between. */
  | { kind: "conflict"; theirs: FullServerMatch }
  /** The server won't take it, and trying again won't help. */
  | { kind: "refused" | "gone"; message: string };

export type StoredMatch = {
  id: string;
  sport: AnySport;
  names: PerSide<string>;
  /** Cricket: the batting order. "a1" in an event is `players.a[0]`. */
  players: PerSide<string[]>;
  /** Tournament matches: who can be picked, or can score a goal. */
  pool: PerSide<Person[]>;
  /** Tournament cricket before the toss: who the captains have picked already. */
  picked: PerSide<number[]>;
  rules: object;
  /** Cricket: null until the toss of a tournament match. */
  toss: Toss | null;
  tournament: string | null;
  quick: boolean;
  created_at: number;
  updated_at: number;
  events: LoggedEvent[];
  close: Close;
  /** Send it to the server as it's scored. Always true for tournament matches. */
  shared: boolean;
  server_id: number | null;
  share_url: string | null;
  synced: string[];
  sent: string[];
  close_synced: Close;
  /** Names were changed here since they were last sent. */
  renamed: boolean;
  problem: Problem | null;
  /** Side B is shown on the left. */
  flipped: boolean;
  /** Changes of ends already answered. */
  ends_seen: number;
};

const PREFIX = "match:";
const byNewest = (a: StoredMatch, b: StoredMatch) => b.updated_at - a.updated_at;

function load(): Map<string, StoredMatch> {
  const all = new Map<string, StoredMatch>();
  for (const key of kv.keys()) {
    if (!key.startsWith(PREFIX)) continue;
    try {
      const match = JSON.parse(kv.get(key)!) as StoredMatch;
      all.set(match.id, match);
    } catch (error) {
      console.warn(`Couldn’t read ${key}`, error); // left on disk, so nothing is lost
    }
  }
  return all;
}

const store = new Store<Map<string, StoredMatch>>(load());

export const getMatch = (id: string): StoredMatch | undefined => store.get().get(id);
export const allMatches = (): StoredMatch[] => [...store.get().values()].sort(byNewest);
export const useMatches = (): StoredMatch[] => [...useStore(store).values()].sort(byNewest);
export const useMatch = (id: string): StoredMatch | undefined => useStore(store).get(id);

/** Told about every change a scorer makes, so it can be sent. */
let onScored: (id: string) => void = () => {};
export const whenScored = (tell: (id: string) => void): void => {
  onScored = tell;
};

function put(match: StoredMatch): StoredMatch {
  kv.set(PREFIX + match.id, JSON.stringify(match));
  store.set(new Map(store.get()).set(match.id, match));
  return match;
}

/** Change anything but the score. */
export function patch(id: string, change: Partial<StoredMatch>): void {
  const match = getMatch(id);
  if (match) put({ ...match, ...change });
}

function score(id: string, change: (match: StoredMatch) => Partial<StoredMatch>): void {
  const match = getMatch(id);
  if (!match) return;
  put({ ...match, ...change(match), updated_at: Date.now() });
  onScored(id);
}

export const addEvent = (id: string, event: BallEvent | SportEvent): void =>
  score(id, (m) => ({ events: [...m.events, { ...event, id: Crypto.randomUUID() }] }));

export const undo = (id: string): void =>
  score(id, (m) => (m.close ? { close: null } : { events: m.events.slice(0, -1) }));

/** Correct names. Only quick matches: a tournament's names belong to its organiser. */
export const rename = (id: string, names: PerSide<string>, players: PerSide<string[]>): void =>
  score(id, (m) => ({
    names,
    players,
    renamed: m.server_id !== null,
    // A name may be why the server said no, so try again with the new one.
    problem: m.problem?.kind === "refused" ? null : m.problem,
  }));

export const setClose = (id: string, close: Close): void => score(id, () => ({ close }));

export function setShared(id: string): void {
  score(id, () => ({ shared: true, problem: null }));
}

const EMPTY = {
  events: [],
  close: null,
  server_id: null,
  share_url: null,
  synced: [],
  sent: [],
  close_synced: null,
  renamed: false,
  problem: null,
  flipped: false,
  ends_seen: 0,
};

export type NewMatch = {
  sport: AnySport;
  names: PerSide<string>;
  players?: PerSide<string[]>;
  rules: Partial<CricketRules> | object;
  toss?: Toss;
};

export function createMatch(given: NewMatch): StoredMatch {
  const now = Date.now();
  return put({
    ...EMPTY,
    id: Crypto.randomUUID(),
    sport: given.sport,
    names: given.names,
    players: given.players ?? { a: [], b: [] },
    pool: { a: [], b: [] },
    picked: { a: [], b: [] },
    rules: given.rules,
    toss: given.toss ?? null,
    tournament: null,
    quick: true,
    created_at: now,
    updated_at: now,
    shared: false,
  });
}

export function removeLocal(id: string): void {
  kv.remove(PREFIX + id);
  const all = new Map(store.get());
  all.delete(id);
  store.set(all);
}

/** What the server's copy says about everything but how we show it. */
const fromServer = (s: FullServerMatch) => ({
  sport: s.sport,
  names: { a: s.a.name, b: s.b.name },
  players: { a: s.a.players ?? [], b: s.b.players ?? [] },
  pool: { a: s.a.pool ?? [], b: s.b.pool ?? [] },
  picked: { a: s.a.picked ?? [], b: s.b.picked ?? [] },
  rules: s.rules,
  toss: s.toss ?? null,
  tournament: s.tournament,
  quick: s.quick,
  events: s.events,
  close: s.close,
  shared: true,
  server_id: s.id,
  share_url: s.share_url,
  synced: s.events.map((e) => e.id),
  sent: [],
  close_synced: s.close,
  problem: null,
});

const sameClose = (a: Close, b: Close) => JSON.stringify(a) === JSON.stringify(b);

export const hasUnsent = (m: StoredMatch): boolean =>
  m.sent.length > 0 ||
  m.renamed ||
  !sameClose(m.close, m.close_synced) ||
  m.synced.length !== m.events.length ||
  m.synced.some((id, i) => m.events[i].id !== id);

/** Keep the server's copy of a match here, unless this phone has scoring it hasn't sent. */
export function adopt(server: FullServerMatch): string {
  const existing = [...store.get().values()].find((m) => m.server_id === server.id);
  if (existing && hasUnsent(existing)) return existing.id;
  const now = Date.now();
  const base = existing ?? {
    ...EMPTY,
    id: `server-${server.id}`,
    created_at: now,
    updated_at: now,
  };
  return put({ ...base, ...fromServer(server) }).id;
}

/** In a conflict: the match as the other phone scored it. */
export const theirCopy = (m: StoredMatch): StoredMatch =>
  m.problem?.kind === "conflict" ? { ...m, ...fromServer(m.problem.theirs) } : m;

/** Settle a conflict by taking the other phone's scoring. */
export function takeTheirs(id: string): void {
  const match = getMatch(id);
  if (match) put({ ...theirCopy(match), updated_at: Date.now() });
}

/** Settle a conflict by replacing the other phone's scoring with ours. */
export function keepMine(id: string): void {
  score(id, (m) => {
    if (m.problem?.kind !== "conflict") return {};
    const theirs = m.problem.theirs.events.map((e) => e.id);
    let same = 0;
    while (same < theirs.length && theirs[same] === m.events[same]?.id) same += 1;
    // New ids, because the server never brings back an event that was undone.
    const events = m.events.map((e, i) => (i < same ? e : { ...e, id: Crypto.randomUUID() }));
    return {
      events,
      synced: theirs,
      sent: [],
      close_synced: m.problem.theirs.close,
      problem: null,
    };
  });
}
