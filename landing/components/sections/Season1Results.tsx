import { ArrowUpRight, Trophy } from "lucide-react";
import { site, type Innings, type Result } from "@/content/site";

/** One side of a result: team, score and overs, with the winner in full steel. */
function Side({ inn, won }: { inn: Innings; won: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-4">
      <span className={`min-w-0 ${won ? "font-semibold text-steel" : "text-muted"}`}>{inn.team}</span>
      <span className="shrink-0 tabular-nums">
        <span className={`text-lg font-semibold ${won ? "text-steel" : "text-muted"}`}>{inn.score}</span>{" "}
        <span className="text-sm text-dim">({inn.overs})</span>
      </span>
    </div>
  );
}

function winnerOf(r: Result) {
  return r.winner === "first" ? r.first.team : r.second.team;
}

function ResultCard({ r, big = false, reveal = true }: { r: Result; big?: boolean; reveal?: boolean }) {
  return (
    <li data-reveal={reveal || undefined} className={`rounded-sm border border-line bg-panel p-5 ${big ? "md:p-6" : ""}`}>
      <p className={`label mb-3 ${big ? "text-papaya" : "text-muted"}`}>{r.stage}</p>
      <div className="flex flex-col gap-1.5">
        <Side inn={r.first} won={r.winner === "first"} />
        <Side inn={r.second} won={r.winner === "second"} />
      </div>
      <p className="mt-3 text-[0.9375rem] text-muted">
        {winnerOf(r)} {r.margin}
      </p>
    </li>
  );
}

/** Season 1 results: champion, knockouts, both group tables and every group match. */
export default function Season1Results() {
  const { results } = site.season1;
  const [final, ...semis] = results.knockouts;

  return (
    <div className="mt-20">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h3 data-reveal className="text-2xl font-bold tracking-tight md:text-[1.75rem]">
          Results
        </h3>
        <a
          data-reveal
          href={results.source}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 text-sm text-muted transition-colors hover:text-steel"
        >
          Full scorecards on CricHeroes
          <ArrowUpRight size={16} aria-hidden />
        </a>
      </div>

      {/* Champion and knockouts */}
      <div className="mt-8 grid gap-3 lg:grid-cols-12 lg:gap-4">
        <div data-reveal className="flex flex-col justify-between gap-8 rounded-sm bg-papaya p-6 text-papaya-ink md:p-8 lg:col-span-5">
          <Trophy size={32} aria-hidden />
          <div>
            <p className="label mb-2">Champions</p>
            <p className="display text-[clamp(2.25rem,5vw,3.75rem)] [overflow-wrap:anywhere]">{results.champion}</p>
            <p className="mt-4 text-base">
              Runners-up: <span className="font-semibold">{results.runnerUp}</span>
            </p>
          </div>
        </div>
        <div className="grid gap-3 lg:col-span-7 lg:gap-4">
          <ul>
            <ResultCard r={final} big />
          </ul>
          <ul className="grid gap-3 sm:grid-cols-2 lg:gap-4">
            {semis.map((r) => (
              <ResultCard key={r.stage} r={r} />
            ))}
          </ul>
        </div>
      </div>

      {/* Group tables */}
      <div className="mt-3 grid gap-3 md:grid-cols-2 lg:mt-4 lg:gap-4">
        {results.tables.map((t) => (
          <div key={t.name} data-reveal className="overflow-x-auto rounded-sm border border-line bg-panel">
            <table className="w-full text-left text-sm">
              <caption className="label px-4 pt-5 pb-3 sm:px-5 text-left text-muted">{t.name}</caption>
              <thead className="text-dim">
                <tr className="border-b border-line">
                  <th scope="col" className="px-4 py-2 font-normal sm:px-5">Team</th>
                  <th scope="col" className="px-1.5 py-2 text-right sm:px-2 font-normal"><abbr title="Played" className="no-underline">P</abbr></th>
                  <th scope="col" className="px-1.5 py-2 text-right sm:px-2 font-normal"><abbr title="Won" className="no-underline">W</abbr></th>
                  <th scope="col" className="px-1.5 py-2 text-right sm:px-2 font-normal"><abbr title="Lost" className="no-underline">L</abbr></th>
                  <th scope="col" className="px-1.5 py-2 text-right sm:px-2 font-normal"><abbr title="Points" className="no-underline">Pts</abbr></th>
                  <th scope="col" className="pr-4 pl-2 py-2 text-right font-normal sm:pr-5"><abbr title="Net run rate" className="no-underline">NRR</abbr></th>
                </tr>
              </thead>
              <tbody className="tabular-nums">
                {t.rows.map((row, i) => {
                  const through = i < 2;
                  return (
                    <tr key={row.team} className="border-b border-line last:border-0">
                      <th scope="row" className={`relative px-4 py-3 font-normal sm:px-5 ${through ? "text-steel" : "text-muted"}`}>
                        {through && <span aria-hidden className="absolute top-3 bottom-3 left-0 w-0.5 bg-papaya" />}
                        {row.team}
                        {through && <span className="sr-only"> (through to the semi-finals)</span>}
                      </th>
                      <td className="px-1.5 py-3 text-right sm:px-2 text-muted">{row.played}</td>
                      <td className="px-1.5 py-3 text-right sm:px-2 text-muted">{row.won}</td>
                      <td className="px-1.5 py-3 text-right sm:px-2 text-muted">{row.lost}</td>
                      <td className="px-1.5 py-3 text-right sm:px-2 font-semibold">{row.points}</td>
                      <td className="pr-4 pl-2 py-3 text-right text-muted sm:pr-5">{row.nrr}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ))}
      </div>
      <p data-reveal className="mt-3 text-[0.9375rem] text-muted">
        Top two in each group went through. Teams level on points are split by net run rate.
      </p>

      {/* Every group match */}
      <details data-reveal className="group mt-8 rounded-sm border border-line">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-5 py-4 font-semibold [&::-webkit-details-marker]:hidden">
          All {results.league.length} group matches
          <span aria-hidden className="text-papaya transition-transform duration-300 group-open:rotate-45">+</span>
        </summary>
        <ul className="grid gap-3 border-t border-line p-3 sm:grid-cols-2 lg:grid-cols-3 lg:gap-4 lg:p-4">
          {results.league.map((r, i) => (
            <ResultCard key={i} r={r} reveal={false} />
          ))}
        </ul>
      </details>
    </div>
  );
}
