/** Tournaments, read from the server (api/tournaments.py). Nothing here is kept on the phone. */
import { useFocusEffect } from "expo-router";
import { useCallback, useRef, useState } from "react";

import { ApiError, request } from "./api";

export type TournamentCard = {
  slug: string;
  name: string;
  sport: string;
  status: string;
  status_text: string;
  venue: string;
  /** "2027-02-14" */
  starts_on: string | null;
  url: string;
};
export type Fixture = {
  id: number;
  number: number | null;
  code: string;
  a: string;
  b: string;
  /** A side that isn't decided yet reads like "Winner SF1". */
  decided: { a: boolean; b: boolean };
  live: boolean;
  winner: "a" | "b" | null;
  result_text: string;
  scheduled_at: string | null;
  group: string;
  url: string | null;
};
export type TableRow = {
  position: number;
  team: string;
  qualifies: boolean;
  played: number;
  /** "2 won, 1 lost" */
  record: string;
  /** What splits teams level on points: the tournament's `decider` says what it is. */
  decider: string;
  points: number;
};
export type Tournament = TournamentCard & {
  run_by: string;
  takes_entries: boolean;
  has_leaders: boolean;
  stages: { name: string; matches: Fixture[] }[];
  decider: { short: string; name: string };
  tables: { name: string; qualifiers: number; rows: TableRow[] }[];
};

type Failure = "offline" | "missing";

/** Asks each time the screen is opened, and keeps the last answer if that fails. */
function useFetched<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [failed, setFailed] = useState<Failure | null>(null);
  const latest = useRef(0);
  const reload = useCallback(async () => {
    const mine = ++latest.current;
    try {
      const fresh = await request<T>(path);
      if (mine !== latest.current) return; // a slower, older answer
      setData(fresh);
      setFailed(null);
    } catch (error) {
      if (mine !== latest.current) return;
      setFailed(error instanceof ApiError && error.status === 404 ? "missing" : "offline");
    }
  }, [path]);
  useFocusEffect(
    useCallback(() => {
      void reload();
    }, [reload]),
  );
  return { data, failed, reload };
}

/** The Live tab works without these, so it says nothing if they can't be fetched. */
export function useTournaments() {
  const { data, reload } = useFetched<{ tournaments: TournamentCard[] }>("/tournaments/");
  return { data: data?.tournaments ?? null, reload };
}

export const useTournament = (slug: string) =>
  useFetched<Tournament>(`/tournaments/${encodeURIComponent(slug)}/`);
