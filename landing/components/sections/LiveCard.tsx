"use client";

import { ArrowUpRight } from "lucide-react";
import { appUrl } from "@/lib/app";
import { type Cell, type LiveMatch } from "@/lib/live";

const TONE: Record<Cell["tone"], string> = {
  dot: "bg-panel-3 text-muted",
  run: "bg-panel-3 text-steel",
  boundary: "bg-papaya text-papaya-ink",
  wicket: "bg-steel text-ground",
  extra: "bg-panel-3 text-papaya",
  empty: "shadow-[inset_0_0_0_1px_rgb(236_237_239/0.12)]",
};

/** The score of a match being played now, in the hero where the ball usually spins. */
export default function LiveCard({ match, more, className = "" }: { match: LiveMatch; more: number; className?: string }) {
  const { score } = match;
  const batting = match.teams.find((t) => t.batting) ?? match.teams[0];
  const fielding = match.teams.find((t) => t !== batting) ?? match.teams[1];
  const label = [match.tournament, match.number ? `Match ${match.number}` : "", match.venue].filter(Boolean).join(" · ");

  return (
    <article
      aria-labelledby={`live-${match.id}`}
      className={`live-card rounded-md bg-panel/90 p-5 shadow-[inset_0_0_0_1px_rgb(236_237_239/0.1),0_30px_80px_-20px_rgb(255_106_19/0.25)] backdrop-blur-xl sm:p-6 ${className}`}
    >
      <header className="flex items-center justify-between gap-3">
        <p className="flex shrink-0 items-center gap-2.5 whitespace-nowrap text-sm font-semibold text-papaya">
          <span className="pulse-dot" aria-hidden="true" />
          {match.status === "innings_break" ? "Innings break" : "Live now"}
        </p>
        <p className="truncate text-sm text-dim">{label}</p>
      </header>

      <h2 id={`live-${match.id}`} className="sr-only">
        {batting.name} against {fielding.name}
      </h2>

      <div className="mt-5 flex items-end justify-between gap-4">
        <div className="min-w-0">
          <p className="display text-2xl leading-none text-steel">{batting.code}</p>
          <p className="mt-1 truncate text-sm text-muted">{batting.name} batting</p>
        </div>
        {score && (
          <p className="text-right" aria-live="polite" aria-atomic="true">
            <span key={`${score.runs}-${score.wickets}`} className="live-score display block text-[clamp(3.5rem,6vw,5.5rem)] leading-[0.85] tabular-nums">
              {score.runs}
              <span className="text-muted">/{score.wickets}</span>
            </span>
            <span className="mt-1 block text-sm tabular-nums text-muted">
              {score.overs} of {score.max_overs} overs
            </span>
          </p>
        )}
      </div>

      <p className="mt-3 text-sm text-muted">
        {score?.need != null ? (
          <>
            <span className="font-semibold text-steel">Need {score.need}</span> off {score.balls_left} balls
          </>
        ) : (
          <>v {fielding.name}</>
        )}
      </p>

      {match.over.length > 0 && (
        <ol className="mt-5 flex flex-wrap gap-1.5" aria-label="This over">
          {match.over.map((c, i) => (
            <li
              key={i}
              className={`grid h-9 min-w-9 place-items-center rounded-[3px] px-1.5 text-sm font-semibold tabular-nums ${TONE[c.tone]}`}
            >
              {c.mark || <span className="sr-only">To come</span>}
            </li>
          ))}
        </ol>
      )}

      {(match.batters.length > 0 || match.bowler) && (
        <dl className="mt-5 grid gap-2 border-t border-line pt-4 text-sm">
          {match.batters.map((b) => (
            <div key={b.name} className="flex items-baseline justify-between gap-3">
              <dt className="truncate">
                {b.name}
                {b.on_strike && <span className="ml-1 text-papaya" aria-label="on strike">*</span>}
              </dt>
              <dd className="shrink-0 tabular-nums">
                <span className="font-semibold">{b.runs}</span> <span className="text-dim">({b.balls})</span>
              </dd>
            </div>
          ))}
          {match.bowler && (
            <div className="flex items-baseline justify-between gap-3 text-muted">
              <dt className="truncate">{match.bowler.name} bowling</dt>
              <dd className="shrink-0 tabular-nums">{match.bowler.figures}</dd>
            </div>
          )}
        </dl>
      )}

      <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-3">
        <a href={appUrl(match.url)} className="btn btn-primary min-h-11 px-5 text-sm">
          Follow live
          <ArrowUpRight size={16} className="btn-icon" aria-hidden />
        </a>
        {more > 0 && (
          <a href={appUrl("/live/")} className="link-sweep text-sm font-medium text-muted hover:text-steel">
            {more} more live
          </a>
        )}
      </div>
    </article>
  );
}
