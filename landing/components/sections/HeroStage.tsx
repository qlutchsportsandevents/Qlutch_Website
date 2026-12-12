"use client";

import { useLiveMatches } from "@/lib/live";
import LiveCard from "./LiveCard";

/**
 * The right side of the hero: the score of a match being played (nothing otherwise;
 * the background video fills the space).
 * "aside" is the laptop slot (and the phone background); "inline" sits in the phone's flow.
 */
export default function HeroStage({ slot }: { slot: "aside" | "inline" }) {
  const live = useLiveMatches();
  const match = live[0];

  if (slot === "inline") {
    return match ? <LiveCard match={match} more={live.length - 1} className="live-enter mt-10 lg:hidden" /> : null;
  }
  if (!match) return null;
  return (
    <div className="absolute top-1/2 right-[max(40px,calc((100vw-1360px)/2+40px))] hidden w-[min(30rem,40vw)] -translate-y-[45%] lg:block">
      <LiveCard match={match} more={live.length - 1} className="live-enter" />
    </div>
  );
}
