"use client";

import { useEffect, useRef, useState } from "react";
import Image from "next/image";
import { Calendar, MapPin, Maximize2 } from "lucide-react";
import { site, type Clip } from "@/content/site";
import { fmtDate } from "@/lib/date";
import { ScrollTrigger } from "@/lib/gsap";
import { useReveal } from "@/components/ui/useReveal";
import VideoTile from "@/components/ui/VideoTile";
import Lightbox, { type LightboxMedia } from "@/components/ui/Lightbox";
import SectionHead from "./SectionHead";
import SeasonResults from "./SeasonResults";

/**
 * Tile shapes for the photo mosaic, in photo order. On a 4-column grid they fill
 * three full rows: one big (2x2), one wide (2x1), six singles.
 */
const TILE = [
  "col-span-2 row-span-2",
  "col-span-2",
  "",
  "",
  "",
  "",
  "",
  "",
];

/** Newest first. Add the next season to this list once it has been played. */
const SEASONS = [
  { id: "season-2", label: "Season 2", data: site.season2, sponsor: undefined },
  { id: "season-1", label: "Season 1", data: site.season1, sponsor: site.sponsors[0] },
];

/** Every tournament so far: photos first, then each season's facts and results in its own tab. */
export default function PastTournaments() {
  const root = useRef<HTMLElement>(null);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const [open, setOpen] = useState<LightboxMedia | null>(null);
  const [season, setSeason] = useState(0);
  useReveal(root);

  // The tabs differ in height, so the sections below need their scroll positions measured again.
  useEffect(() => {
    ScrollTrigger.refresh();
  }, [season]);

  const onTabKey = (e: React.KeyboardEvent) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const next = (season + step + SEASONS.length) % SEASONS.length;
    setSeason(next);
    tabs.current[next]?.focus();
  };

  const { season1, clips } = site;
  const sortedClips = [...clips].sort((a, b) => Number(!!b.featured) - Number(!!a.featured));

  const clipMedia = (c: Clip): LightboxMedia => ({
    mp4: c.mp4,
    webm: c.webm,
    poster: c.poster,
    title: c.title,
    meta: `${c.venue} · ${fmtDate(c.date)}`,
    vertical: c.orientation === "vertical",
  });

  return (
    <section id="past-tournaments" ref={root} aria-labelledby="past-tournaments-title" className="py-28 max-sm:pt-16 max-sm:pb-20 md:py-40">
      <div className="wrap">
        <SectionHead
          id="past-tournaments"
          title={
            <>
              Past <span className="text-papaya">tournaments</span>
            </>
          }
          meta="Two seasons of the Qlutch Champions Trophy, both played in December 2026."
          className="mb-12 max-sm:mb-8"
        />

        {/* Photo mosaic; on phones, one swipeable row that runs to the screen edges */}
        <ul className="grid auto-rows-[160px] grid-cols-2 gap-2 max-sm:-mx-5 max-sm:flex max-sm:snap-x max-sm:snap-mandatory max-sm:scroll-px-5 max-sm:overflow-x-auto max-sm:overflow-y-hidden max-sm:px-5 max-sm:[scrollbar-width:none] max-sm:[&::-webkit-scrollbar]:hidden sm:auto-rows-[200px] md:auto-rows-[230px] md:grid-cols-4 md:gap-3">
          {season1.photos.map((p, i) => (
            <li key={p.src} data-reveal className={`max-sm:aspect-[3/2] max-sm:w-[84%] max-sm:shrink-0 max-sm:snap-start ${TILE[i] ?? ""}`}>
              <button
                type="button"
                onClick={() =>
                  setOpen({ kind: "image", src: p.src, alt: p.alt, width: p.width, height: p.height, title: season1.name, meta: `${season1.venue} · ${fmtDate(season1.date)}` })
                }
                aria-label={`Open photo: ${p.alt}`}
                className="group relative block h-full w-full overflow-hidden rounded-sm bg-panel"
              >
                <Image
                  src={p.src}
                  alt={p.alt}
                  fill
                  sizes={i === 0 ? "(min-width: 768px) 50vw, 100vw" : "(min-width: 768px) 25vw, (min-width: 640px) 50vw, 84vw"}
                  className="object-cover transition-transform duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] group-hover:scale-[1.04]"
                />
                <span
                  aria-hidden="true"
                  className="absolute right-3 bottom-3 grid h-10 w-10 translate-y-2 place-items-center rounded-full bg-ground/80 text-steel opacity-0 backdrop-blur transition-[opacity,transform] duration-300 group-hover:translate-y-0 group-hover:opacity-100 group-focus-visible:translate-y-0 group-focus-visible:opacity-100"
                >
                  <Maximize2 size={16} />
                </span>
              </button>
            </li>
          ))}
        </ul>

        <p data-reveal className="mt-3 text-[0.9375rem] text-muted">
          Photos from Season 1, {fmtDate(season1.date)}
        </p>

        {/* One tab per season */}
        <div role="tablist" aria-label="Season" onKeyDown={onTabKey} className="mt-16 flex gap-8 border-b border-line md:mt-20 md:gap-12">
          {SEASONS.map((s, i) => (
            <button
              key={s.id}
              ref={(el) => {
                tabs.current[i] = el;
              }}
              type="button"
              role="tab"
              id={`${s.id}-tab`}
              aria-selected={season === i}
              aria-controls={s.id}
              tabIndex={season === i ? 0 : -1}
              onClick={() => setSeason(i)}
              className={`display -mb-px border-b-[3px] pt-2 pb-4 text-3xl transition-colors md:text-5xl ${
                season === i ? "border-papaya text-steel" : "border-transparent text-dim hover:text-steel"
              }`}
            >
              {s.label}
            </button>
          ))}
        </div>
        {SEASONS.map((s, i) => (
          <div key={s.id} role="tabpanel" id={s.id} aria-labelledby={`${s.id}-tab`} hidden={season !== i} className="pt-8">
            <h3 className="text-2xl font-bold tracking-tight md:text-[1.75rem]">{s.data.name}</h3>
            <p className="mt-2 max-w-xl text-lg text-muted">{s.data.summary}</p>
            <ul className="mt-5 flex flex-col gap-3 text-muted sm:flex-row sm:flex-wrap sm:gap-x-8">
              <li className="inline-flex items-center gap-2.5">
                <Calendar size={18} className="text-papaya" aria-hidden />
                {fmtDate(s.data.date)}
              </li>
              <li className="inline-flex items-center gap-2.5">
                <MapPin size={18} className="text-papaya" aria-hidden />
                {s.data.venue}
              </li>
              {s.sponsor && (
                <li className="inline-flex items-center gap-3">
                  <span className="text-sm">Sponsored by</span>
                  {s.sponsor.logo ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={s.sponsor.logo} alt={s.sponsor.name} className="h-6 w-auto" loading="lazy" />
                  ) : (
                    <span className="font-semibold text-steel">{s.sponsor.name}</span>
                  )}
                </li>
              )}
            </ul>
            <SeasonResults results={s.data.results} />
          </div>
        ))}

        {/* Clips: left off the page until there are real ones */}
        {sortedClips.length > 0 && (
        <div className="mt-20">
          <h3 data-reveal className="text-2xl font-bold tracking-tight md:text-[1.75rem]">
            Clips
          </h3>
            <ul className="mt-8 grid auto-rows-[220px] grid-cols-2 gap-3 md:auto-rows-[260px] md:grid-cols-4 md:gap-4">
              {sortedClips.map((c, i) => {
                const big = i === 0;
                const tall = c.orientation === "vertical";
                return (
                  <li
                    key={c.id}
                    data-reveal
                    className={big ? "col-span-2 row-span-2" : tall ? "row-span-2" : "col-span-2 md:col-span-1"}
                  >
                    <VideoTile
                      mp4={c.mp4}
                      webm={c.webm}
                      poster={c.poster}
                      label={c.title}
                      onOpen={() => setOpen(clipMedia(c))}
                      className="h-full w-full"
                    >
                      <span className="absolute inset-x-0 bottom-0 p-4 md:p-5">
                        <span className={`block font-bold ${big ? "text-2xl md:text-3xl" : "text-base"}`}>{c.title}</span>
                        <span className="mt-1 block text-[0.9375rem] text-muted">
                          {c.venue} · {fmtDate(c.date)}
                        </span>
                      </span>
                    </VideoTile>
                  </li>
                );
              })}
            </ul>
        </div>
        )}
      </div>
      <Lightbox media={open} onClose={() => setOpen(null)} />
    </section>
  );
}
