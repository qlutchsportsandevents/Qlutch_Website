"use client";

import { useSyncExternalStore } from "react";

/**
 * The live board, from Django's GET /api/v1/live/.
 *
 * On Vercel the landing page and Django share one domain, so the API is same-origin ("").
 * In development Django runs on its own port; NEXT_PUBLIC_API_BASE overrides either.
 */
export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ??
  (process.env.NODE_ENV === "development" ? "http://localhost:8010" : "");

export type Cell = { mark: string; tone: "dot" | "run" | "boundary" | "wicket" | "extra" | "empty" };
export type LiveMatch = {
  id: number;
  url: string;
  tournament: string;
  number: number | null;
  venue: string;
  status: "live" | "innings_break";
  teams: { name: string; code: string; batting: boolean }[];
  score: {
    team: string;
    runs: number;
    wickets: number;
    overs: string;
    max_overs: string;
    target: number | null;
    need?: number;
    balls_left?: number;
    crr: string | null;
  } | null;
  batters: { name: string; runs: number; balls: number; on_strike: boolean }[];
  bowler: { name: string; figures: string } | null;
  over: Cell[];
};

const POLL_MS = 5000;
const EMPTY: LiveMatch[] = [];

let matches: LiveMatch[] = EMPTY;
const listeners = new Set<() => void>();
let timer: ReturnType<typeof setTimeout> | undefined;

async function poll() {
  clearTimeout(timer);
  if (document.visibilityState === "visible") {
    try {
      // The browser revalidates with the ETag, so an unchanged board is a tiny 304.
      const r = await fetch(`${API_BASE}/api/v1/live/`, { cache: "no-cache" });
      if (r.ok) {
        const next: LiveMatch[] = (await r.json()).matches;
        if (JSON.stringify(next) !== JSON.stringify(matches)) {
          matches = next.length ? next : EMPTY;
          listeners.forEach((l) => l());
        }
      }
    } catch {
      // Offline or Django asleep: keep showing what we last had and try again next tick.
    }
  }
  if (listeners.size) timer = setTimeout(poll, POLL_MS);
}

const onVisible = () => document.visibilityState === "visible" && poll();

function subscribe(cb: () => void) {
  listeners.add(cb);
  if (listeners.size === 1) {
    document.addEventListener("visibilitychange", onVisible);
    poll();
  }
  return () => {
    listeners.delete(cb);
    if (!listeners.size) {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
    }
  };
}

/** Matches being played now; empty during the static render and until the first answer. */
export function useLiveMatches() {
  return useSyncExternalStore(subscribe, () => matches, () => EMPTY);
}

export const appUrl = (path: string) => `${API_BASE}${path}`;
