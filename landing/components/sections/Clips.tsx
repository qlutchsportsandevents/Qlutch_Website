"use client";

import { useRef, useState } from "react";
import { site, type Clip } from "@/content/site";
import { useReveal } from "@/components/ui/useReveal";
import VideoTile from "@/components/ui/VideoTile";
import Lightbox, { type LightboxMedia } from "@/components/ui/Lightbox";
import SectionHead from "./SectionHead";

const fmtDate = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });

/** One large tile plus smaller ones; vertical clips get tall tiles. */
export default function Clips() {
  const root = useRef<HTMLElement>(null);
  const [open, setOpen] = useState<LightboxMedia | null>(null);
  useReveal(root);

  const clips = [...site.clips].sort((a, b) => Number(!!b.featured) - Number(!!a.featured));

  const toMedia = (c: Clip): LightboxMedia => ({
    mp4: c.mp4,
    webm: c.webm,
    poster: c.poster,
    title: c.title,
    meta: `${c.venue} · ${fmtDate(c.date)}`,
    vertical: c.orientation === "vertical",
  });

  return (
    <section id="clips" ref={root} aria-labelledby="clips-title" className="py-28 md:py-40">
      <div className="wrap">
        <SectionHead
          id="clips"
          index="04"
          title="Tournament clips"
          meta="Tap a clip to watch it with sound."
          className="mb-14"
        />

        {clips.length ? (
          <ul className="grid auto-rows-[220px] grid-cols-2 gap-3 md:auto-rows-[260px] md:grid-cols-4 md:gap-4">
            {clips.map((c, i) => {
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
                    onOpen={() => setOpen(toMedia(c))}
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
          <ul className="grid auto-rows-[200px] grid-cols-2 gap-3 md:auto-rows-[240px] md:grid-cols-4 md:gap-4">
            {["col-span-2 row-span-2", "row-span-2", "row-span-2", "col-span-2", "col-span-2 md:col-span-1", "col-span-2 md:col-span-1"].map(
              (cls, i) => (
                <li key={i} data-reveal className={`placeholder flex items-end rounded-sm p-5 ${cls} ${i > 3 ? "hidden md:flex" : ""}`}>
                  <p className="text-sm text-muted">
                    <span className="label mb-1 block text-papaya">Placeholder</span>
                    {i === 0 ? "Featured clip. Add clips in content/site.ts → clips (see README)" : "Clip slot"}
                  </p>
                </li>
              ),
            )}
          </ul>
        )}
      </div>
      <Lightbox media={open} onClose={() => setOpen(null)} />
    </section>
  );
}
