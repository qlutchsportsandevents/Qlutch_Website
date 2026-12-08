"use client";

import { useRef, useState } from "react";
import Image from "next/image";
import { Calendar, MapPin, Maximize2 } from "lucide-react";
import { site, type Clip } from "@/content/site";
import { useReveal } from "@/components/ui/useReveal";
import VideoTile from "@/components/ui/VideoTile";
import Lightbox, { type LightboxMedia } from "@/components/ui/Lightbox";
import SectionHead from "./SectionHead";
import Season1Results from "./Season1Results";

const fmtDate = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });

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

/** Season 1: photos from the first tournament, its facts, and a slot for clips. */
export default function Season1() {
  const root = useRef<HTMLElement>(null);
  const [open, setOpen] = useState<LightboxMedia | null>(null);
  useReveal(root);

  const { season1, clips, sponsors } = site;
  const sponsor = sponsors[0];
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
    <section id="season-1" ref={root} aria-labelledby="season-1-title" className="py-28 md:py-40">
      <div className="wrap">
        <div className="mb-12 grid gap-8 lg:grid-cols-12 lg:items-end">
          <SectionHead
            id="season-1"
            index="04"
            title={
              <>
                Season 1<span className="block text-papaya">{season1.name}</span>
              </>
            }
            meta={season1.summary}
            className="lg:col-span-8"
          />
          <ul data-reveal className="flex flex-col gap-3 text-muted lg:col-span-4 lg:items-end lg:text-right">
            <li className="inline-flex items-center gap-2.5">
              <Calendar size={18} className="text-papaya" aria-hidden />
              {fmtDate(season1.date)}
            </li>
            <li className="inline-flex items-center gap-2.5">
              <MapPin size={18} className="text-papaya" aria-hidden />
              {season1.venue}
            </li>
            {sponsor && (
              <li className="inline-flex items-center gap-3">
                <span className="text-sm">Sponsored by</span>
                {sponsor.logo ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={sponsor.logo} alt={sponsor.name} className="h-6 w-auto" loading="lazy" />
                ) : (
                  <span className="font-semibold text-steel">{sponsor.name}</span>
                )}
              </li>
            )}
          </ul>
        </div>

        {/* Photo mosaic */}
        <ul className="grid auto-rows-[160px] grid-cols-2 gap-2 sm:auto-rows-[200px] md:auto-rows-[230px] md:grid-cols-4 md:gap-3">
          {season1.photos.map((p, i) => (
            <li key={p.src} data-reveal className={TILE[i] ?? ""}>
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
                  sizes={i === 0 ? "(min-width: 768px) 50vw, 100vw" : "(min-width: 768px) 25vw, 50vw"}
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

        <Season1Results />

        {/* Clips */}
        <div className="mt-20">
          <h3 data-reveal className="display text-4xl md:text-5xl">
            Clips
          </h3>
          {sortedClips.length ? (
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
                        <span className="mt-1 block text-sm text-muted">
                          {c.venue} · {fmtDate(c.date)}
                        </span>
                      </span>
                    </VideoTile>
                  </li>
                );
              })}
            </ul>
          ) : (
            <ul className="mt-8 grid grid-cols-2 gap-3 md:grid-cols-4 md:gap-4">
              {[0, 1, 2, 3].map((i) => (
                <li
                  key={i}
                  data-reveal
                  className={`placeholder flex aspect-[9/16] items-end rounded-sm p-5 ${i > 1 ? "hidden md:flex" : ""}`}
                >
                  <p className="text-sm text-muted">
                    <span className="label mb-1 block text-papaya">Placeholder</span>
                    {i === 0 ? "Clip slot. Add clips in content/site.ts → clips (see README)" : "Clip slot"}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
      <Lightbox media={open} onClose={() => setOpen(null)} />
    </section>
  );
}
