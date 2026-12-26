/** The live board: GET /api/v1/live/, asked for again every few seconds while on screen. */
import { useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { AppState } from "react-native";

import { request } from "./api";

type Common = {
  id: number;
  sport: string;
  url: string;
  tournament: string;
  number: number | null;
  venue: string;
  status: "live" | "innings_break";
};
export type LiveCricket = Common & {
  teams: { name: string; code: string; batting: boolean }[];
  score: {
    team: string;
    runs: number;
    wickets: number;
    overs: string;
    max_overs: string;
    target: number | null;
  } | null;
};
/** Any other sport: matches/sport_public.py's sport_card. */
export type LiveSport = Common & {
  /** "Game 2", "First half" */
  label: string;
  note: string;
  sides: { name: string; score: string | number; won: number | null; serving: boolean }[];
};
export type LiveMatch = LiveCricket | LiveSport;

const POLL_MS = 5000;

export function useLiveMatches() {
  const [matches, setMatches] = useState<LiveMatch[] | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(async () => {
    try {
      const board = await request<{ matches: LiveMatch[] }>("/live/?sports=all");
      setMatches(board.matches);
      setFailed(false);
    } catch {
      setFailed(true); // keep the last scores on screen; the page says they may be old
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      let timer: ReturnType<typeof setTimeout> | undefined;
      let gone = false;
      const tick = async () => {
        if (AppState.currentState === "active") await load();
        if (!gone) timer = setTimeout(tick, POLL_MS);
      };
      void tick();
      return () => {
        gone = true;
        clearTimeout(timer);
      };
    }, [load]),
  );

  return { matches, failed, reload: load };
}
