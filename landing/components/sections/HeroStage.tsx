"use client";

import { useLiveMatches } from "@/lib/live";
import HeroBall from "./HeroBall";
import LiveCard from "./LiveCard";

/**
 * The right side of the hero: the spinning ball, or the score of a match being played.
 * "aside" is the laptop slot (and the phone background); "inline" sits in the phone's flow.
 */
export default function HeroStage({ slot }: { slot: "aside" | "inline" }) {
  const live = useLiveMatches();
  const match = live[0];

  if (slot === "inline") {
    return match ? <LiveCard match={match} more={live.length - 1} className="live-enter mt-10 lg:hidden" /> : null;
  }
  if (match) {
    return (
      <div className="absolute top-1/2 right-[max(40px,calc((100vw-1360px)/2+40px))] hidden w-[min(30rem,40vw)] -translate-y-[45%] lg:block">
        <LiveCard match={match} more={live.length - 1} className="live-enter" />
      </div>
    );
  }
  return (
    <HeroBall className="hero-fade pointer-events-none absolute top-[4%] -right-[45%] -z-10 w-[105%] opacity-25 sm:top-[10%] sm:-right-[20%] sm:w-[80%] sm:opacity-40 lg:top-1/2 lg:right-[-4%] lg:w-[52%] lg:-translate-y-[55%] lg:opacity-100" />
  );
}
