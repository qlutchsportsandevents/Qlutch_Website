/** Sends matches to the server as they're scored, and keeps trying while there's no signal. */
import * as Crypto from "expo-crypto";
import { AppState } from "react-native";

import { ApiError, outdated } from "./api";
import { kv } from "./kv";
import {
  allMatches,
  getMatch,
  hasUnsent,
  patch,
  removeLocal,
  whenScored,
  type FullServerMatch,
  type StoredMatch,
} from "./matches";
import { authed, onSessionChange, signedIn, useUser } from "./session";
import { Store, useStore } from "./store";
import { accepted, nextRequest } from "./syncPlan";

const SOON_MS = 300; // long enough to put a quick undo in the same request
// Every tap without signal counts as a failure too, so this soon reaches its longest. Keep that
// short: people following shouldn't wait long for the result once the signal is back.
const RETRY_MS = [2_000, 4_000, 8_000, 15_000];

const running = new Set<string>();
const timers = new Map<string, { due: number; timer: ReturnType<typeof setTimeout> }>();
const failures = new Store<ReadonlyMap<string, number>>(new Map());

function setFailures(id: string, count: number): void {
  if ((failures.get().get(id) ?? 0) === count) return;
  failures.set(new Map(failures.get()).set(id, count));
}

/** This phone, and a number that only goes up, so a late request can't undo a newer one. */
function sender(): { device: string; number: number } {
  let device = kv.get("device");
  if (!device) kv.set("device", (device = Crypto.randomUUID()));
  const number = Number(kv.get("requests") ?? 0) + 1;
  kv.set("requests", String(number));
  return { device, number };
}

function syncSoon(id: string, delay = SOON_MS): void {
  const due = Date.now() + delay;
  const waiting = timers.get(id);
  if (waiting && waiting.due <= due) return; // fast tapping mustn't keep putting it off
  clearTimeout(waiting?.timer);
  const timer = setTimeout(() => {
    timers.delete(id);
    void run(id);
  }, delay);
  timers.set(id, { due, timer });
}

export function syncAll(): void {
  for (const m of allMatches()) if (needsSync(m)) syncSoon(m.id, 0);
}

const needsSync = (m: StoredMatch) =>
  m.shared && !m.problem && (m.server_id === null || hasUnsent(m));

async function run(id: string): Promise<void> {
  if (running.has(id)) return; // it looks for more when it's done
  running.add(id);
  try {
    for (let m = getMatch(id); m && needsSync(m) && signedIn(); m = getMatch(id)) {
      if (m.server_id === null) await create(m);
      else if (m.renamed) await sendNames(m);
      else await send(m, m.server_id);
      setFailures(id, 0);
    }
  } catch (error) {
    const m = getMatch(id);
    if (m) failed(m, error);
  } finally {
    running.delete(id);
  }
}

const side = (m: StoredMatch, s: "a" | "b") => ({
  name: m.names[s],
  ...(m.sport === "cricket" && { players: m.players[s] }),
});

async function sendNames(m: StoredMatch): Promise<void> {
  const body = { a: side(m, "a"), b: side(m, "b") };
  await authed(`/matches/${m.server_id}/names/`, { method: "POST", body });
  const now = getMatch(m.id);
  // Changed again while that was on its way? Then send it again.
  if (now?.names === m.names && now.players === m.players) patch(m.id, { renamed: false });
}

async function create(m: StoredMatch): Promise<void> {
  const made = await authed<FullServerMatch>("/matches/", {
    method: "POST",
    body: {
      client_id: m.id,
      sport: m.sport,
      a: side(m, "a"),
      b: side(m, "b"),
      rules: m.rules,
      ...(m.sport === "cricket" && { toss: m.toss?.side, decision: m.toss?.decision }),
    },
  });
  patch(m.id, {
    server_id: made.id,
    share_url: made.share_url,
    synced: made.events.map((e) => e.id),
    close_synced: made.close,
  });
}

async function send(m: StoredMatch, serverId: number): Promise<void> {
  const change = nextRequest(m) ?? {
    after: m.synced.at(-1) ?? null, // nothing but how the match was closed
    events: [],
    undo: [],
  };
  const { close } = m;
  const closing = m.sport === "cricket" && m.quick;
  // Saved first: if the reply is lost we still know the server may have these.
  patch(m.id, { sent: [...new Set([...m.sent, ...change.events.map((e) => e.id)])] });
  await authed(`/matches/${serverId}/sync/`, {
    method: "POST",
    body: { ...change, ...sender(), ...(closing && { close }) },
  });
  const now = getMatch(m.id);
  if (!now) return;
  patch(m.id, {
    synced: accepted(now.synced, change),
    sent: [],
    ...(closing && { close_synced: close }),
  });
}

function failed(m: StoredMatch, error: unknown): void {
  if (error instanceof ApiError && error.code === "conflict") {
    patch(m.id, { problem: { kind: "conflict", theirs: error.data.match as FullServerMatch } });
    return;
  }
  if (error instanceof ApiError && (error.status === 404 || error.status === 403)) {
    const message =
      error.status === 404
        ? "This match isn’t on Qlutch any more."
        : "You’re no longer a scorer for this match.";
    patch(m.id, { problem: { kind: "gone", message } });
    return;
  }
  if (error instanceof ApiError && [400, 413, 422].includes(error.status)) {
    patch(m.id, { problem: { kind: "refused", message: error.message } });
    return;
  }
  // No signal, a busy server, or a sign-in that ran out: the scoring is safe here, so wait.
  const count = (failures.get().get(m.id) ?? 0) + 1;
  setFailures(m.id, count);
  if (signedIn()) syncSoon(m.id, RETRY_MS[Math.min(count, RETRY_MS.length) - 1]);
}

/** Delete a match here, and from the server if it's a quick match that was shared. */
export async function deleteMatch(id: string): Promise<void> {
  const m = getMatch(id);
  if (!m) return;
  if (m.quick && m.server_id !== null) {
    try {
      await authed(`/matches/${m.server_id}/`, { method: "DELETE" });
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) throw error;
    }
  }
  clearTimeout(timers.get(id)?.timer);
  timers.delete(id);
  removeLocal(id);
}

export type SyncStatus = "private" | "live" | "sending" | "offline" | "signed_out" | "outdated" | "problem";

export function useSyncStatus(m: StoredMatch): SyncStatus {
  const failing = (useStore(failures).get(m.id) ?? 0) > 0;
  const user = useUser();
  const old = useStore(outdated);
  if (!m.shared) return "private";
  if (m.problem) return "problem";
  if (!needsSync(m)) return "live";
  if (old) return "outdated";
  if (!user) return "signed_out";
  return failing ? "offline" : "sending";
}

/** Called once, when the app starts. */
export function startSyncing(): () => void {
  whenScored((id) => {
    const m = getMatch(id);
    if (m && needsSync(m)) syncSoon(id);
  });
  syncAll();
  const front = AppState.addEventListener("change", (state) => {
    if (state === "active") syncAll();
  });
  const session = onSessionChange(syncAll);
  return () => {
    front.remove();
    session();
  };
}
