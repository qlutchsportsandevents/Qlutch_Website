"use client";

import { useEffect, useId, useRef, useState } from "react";
import { animate, m, useMotionValue } from "motion/react";
import { ChevronLeft, ChevronRight, Heart, Star, ArrowUpRight } from "lucide-react";
import { site } from "@/content/site";
import { useReveal } from "@/components/ui/useReveal";
import { GoogleG, InstagramIcon } from "@/components/ui/Icons";
import VideoTile from "@/components/ui/VideoTile";
import Lightbox, { type LightboxMedia } from "@/components/ui/Lightbox";
import SectionHead from "./SectionHead";

type TabId = "google" | "instagram" | "video";
const TABS: { id: TabId; label: string }[] = [
  { id: "google", label: "Google reviews" },
  { id: "instagram", label: "Instagram" },
  { id: "video", label: "Video" },
];

const fmtDate = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });

export default function Reviews() {
  const root = useRef<HTMLElement>(null);
  const [tab, setTab] = useState<TabId>("google");
  const [media, setMedia] = useState<LightboxMedia | null>(null);
  const tabRefs = useRef<Record<TabId, HTMLButtonElement | null>>({ google: null, instagram: null, video: null });
  const uid = useId();
  useReveal(root);

  // Arrow keys move between tabs (WAI-ARIA tabs pattern).
  const onKey = (e: React.KeyboardEvent) => {
    const i = TABS.findIndex((t) => t.id === tab);
    let next = -1;
    if (e.key === "ArrowRight") next = (i + 1) % TABS.length;
    if (e.key === "ArrowLeft") next = (i - 1 + TABS.length) % TABS.length;
    if (e.key === "Home") next = 0;
    if (e.key === "End") next = TABS.length - 1;
    if (next < 0) return;
    e.preventDefault();
    setTab(TABS[next].id);
    tabRefs.current[TABS[next].id]?.focus();
  };

  const { reviews, brand } = site;

  return (
    <section id="reviews" ref={root} aria-labelledby="reviews-title" className="overflow-hidden bg-panel py-28 md:py-40">
      <div className="wrap">
        <div className="mb-12 flex flex-col justify-between gap-8 lg:flex-row lg:items-end">
          <SectionHead id="reviews" index="06" title="What players say" meta="Reviews from Google, Instagram and the teams themselves." />
          {brand.googleReviewUrl ? (
            <a data-reveal href={brand.googleReviewUrl} target="_blank" rel="noopener noreferrer" className="btn btn-ghost shrink-0">
              <GoogleG size={18} />
              Review us on Google
              <ArrowUpRight size={16} className="btn-icon" aria-hidden />
            </a>
          ) : (
            <span data-reveal className="btn btn-ghost shrink-0 cursor-not-allowed opacity-60" aria-disabled="true">
              <GoogleG size={18} />
              Review us on Google
              <span className="rounded-full bg-panel-3 px-2 py-0.5 text-xs font-semibold">Soon</span>
            </span>
          )}
        </div>

        <div data-reveal role="tablist" aria-label="Review sources" onKeyDown={onKey} className="relative mb-10 flex w-full gap-1 border-b border-line sm:w-fit">
          {TABS.map((t) => {
            const selected = t.id === tab;
            return (
              <button
                key={t.id}
                ref={(el) => {
                  tabRefs.current[t.id] = el;
                }}
                role="tab"
                type="button"
                id={`${uid}-tab-${t.id}`}
                aria-selected={selected}
                aria-controls={`${uid}-panel-${t.id}`}
                tabIndex={selected ? 0 : -1}
                onClick={() => setTab(t.id)}
                className={`relative min-h-12 flex-1 px-4 text-sm font-semibold whitespace-nowrap transition-colors sm:flex-none sm:px-6 ${
                  selected ? "text-steel" : "text-muted hover:text-steel"
                }`}
              >
                {t.label}
                {selected && (
                  <m.span
                    layoutId={`${uid}-indicator`}
                    className="absolute inset-x-0 -bottom-px h-[3px] bg-papaya"
                    transition={{ type: "spring", stiffness: 420, damping: 34 }}
                  />
                )}
              </button>
            );
          })}
        </div>

        <div role="tabpanel" id={`${uid}-panel-${tab}`} aria-labelledby={`${uid}-tab-${tab}`} tabIndex={0}>
          <Carousel key={tab}>
            {tab === "google" &&
              (reviews.google.length
                ? reviews.google.map((r) => (
                    <Card key={r.name + r.date}>
                      <Stars rating={r.rating} />
                      <p className="mt-5 flex-1 text-lg leading-relaxed">{r.text}</p>
                      <footer className="mt-6 flex items-center justify-between border-t border-line pt-4 text-sm">
                        <span className="font-semibold">{r.name}</span>
                        <span className="text-dim">{fmtDate(r.date)}</span>
                      </footer>
                    </Card>
                  ))
                : [0, 1, 2].map((i) => (
                    <Card key={i} placeholder>
                      <Stars rating={0} />
                      <Bars />
                      <Note>Paste a real Google review into content/site.ts → reviews.google</Note>
                    </Card>
                  )))}

            {tab === "instagram" &&
              (reviews.instagram.length
                ? reviews.instagram.map((c) => (
                    <Card key={c.handle + c.text}>
                      <div className="flex gap-3">
                        <span aria-hidden="true" className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-panel-3 text-sm font-bold uppercase">
                          {c.handle.slice(0, 1)}
                        </span>
                        <p className="leading-relaxed">
                          <span className="mr-1.5 font-semibold">@{c.handle}</span>
                          {c.text}
                        </p>
                      </div>
                      <footer className="mt-auto flex items-center justify-between pt-6 text-sm text-muted">
                        <span className="inline-flex items-center gap-1.5">
                          <Heart size={15} aria-hidden /> {c.likes} likes
                        </span>
                        {c.postUrl && (
                          <a href={c.postUrl} target="_blank" rel="noopener noreferrer" className="link-sweep text-steel">
                            View post
                          </a>
                        )}
                      </footer>
                    </Card>
                  ))
                : [0, 1, 2].map((i) => (
                    <Card key={i} placeholder>
                      <div className="flex gap-3">
                        <span className="h-10 w-10 shrink-0 rounded-full bg-panel-3" aria-hidden="true" />
                        <div className="flex-1">
                          <InstagramIcon size={18} className="text-dim" />
                          <Bars count={2} />
                        </div>
                      </div>
                      <Note>Paste a real Instagram comment into content/site.ts → reviews.instagram</Note>
                    </Card>
                  )))}

            {tab === "video" &&
              (reviews.video.length
                ? reviews.video.map((v) => (
                    <div key={v.mp4} className="w-[68vw] shrink-0 sm:w-[260px]">
                      <VideoTile
                        mp4={v.mp4}
                        webm={v.webm}
                        poster={v.poster}
                        label={`${v.name}'s testimonial`}
                        onOpen={() =>
                          setMedia({ mp4: v.mp4, webm: v.webm, poster: v.poster, title: v.name, meta: v.caption, vertical: true })
                        }
                        className="aspect-[9/16] w-full"
                      >
                        <span className="absolute inset-x-0 bottom-0 p-4">
                          <span className="block font-bold">{v.name}</span>
                          {v.caption && <span className="block text-sm text-muted">{v.caption}</span>}
                        </span>
                      </VideoTile>
                    </div>
                  ))
                : [0, 1, 2, 3].map((i) => (
                    <div key={i} className="placeholder flex aspect-[9/16] w-[68vw] shrink-0 items-end rounded-sm p-5 sm:w-[260px]">
                      <Note>Video testimonial slot. Add to content/site.ts → reviews.video</Note>
                    </div>
                  )))}
          </Carousel>
        </div>
      </div>
      <Lightbox media={media} onClose={() => setMedia(null)} />
    </section>
  );
}

/* ------------------------------------------------------------ pieces */

function Card({ children, placeholder }: { children: React.ReactNode; placeholder?: boolean }) {
  return (
    <article
      className={`flex min-h-[280px] w-[84vw] shrink-0 flex-col rounded-sm p-6 transition-transform duration-300 sm:w-[380px] md:p-7 ${
        placeholder ? "placeholder" : "bg-panel-2 panel-edge hover:-translate-y-1"
      }`}
    >
      {children}
    </article>
  );
}

function Stars({ rating }: { rating: number }) {
  return (
    <div className="flex gap-1" role="img" aria-label={rating ? `${rating} out of 5 stars` : "Star rating"}>
      {[1, 2, 3, 4, 5].map((n) => (
        <Star key={n} size={18} aria-hidden className={n <= rating ? "fill-papaya text-papaya" : "text-dim"} />
      ))}
    </div>
  );
}

function Bars({ count = 3 }: { count?: number }) {
  return (
    <div className="mt-5 space-y-2.5" aria-hidden="true">
      {Array.from({ length: count }, (_, i) => (
        <span key={i} className="block h-2.5 rounded-full bg-steel/10" style={{ width: `${92 - i * 18}%` }} />
      ))}
    </div>
  );
}

function Note({ children }: { children: React.ReactNode }) {
  return (
    <p className="mt-auto pt-6 text-sm text-muted">
      <span className="label mb-1 block text-papaya">Placeholder</span>
      {children}
    </p>
  );
}

/**
 * Horizontal carousel: drag with momentum (mouse or touch), or use the arrow buttons.
 * A drag never counts as a click on the card under it.
 */
function Carousel({ children }: { children: React.ReactNode }) {
  const viewport = useRef<HTMLDivElement>(null);
  const track = useRef<HTMLDivElement>(null);
  const x = useMotionValue(0);
  const dragged = useRef(false);
  const [bounds, setBounds] = useState({ left: 0, right: 0 });

  useEffect(() => {
    const measure = () => {
      if (!viewport.current || !track.current) return;
      const left = Math.min(0, viewport.current.clientWidth - track.current.scrollWidth);
      setBounds({ left, right: 0 });
    };
    measure();
    const ro = new ResizeObserver(measure);
    if (viewport.current) ro.observe(viewport.current);
    if (track.current) ro.observe(track.current);
    return () => ro.disconnect();
  }, []);

  const step = (dir: 1 | -1) => {
    const w = viewport.current?.clientWidth ?? 400;
    const target = Math.max(bounds.left, Math.min(0, x.get() - dir * w * 0.8));
    animate(x, target, { type: "spring", stiffness: 260, damping: 32 });
  };

  return (
    <div>
      <div ref={viewport} className="overflow-visible">
        <m.div
          ref={track}
          drag={bounds.left < 0 ? "x" : false}
          dragConstraints={bounds}
          dragElastic={0.12}
          dragTransition={{ power: 0.25, timeConstant: 260 }}
          onDragStart={() => (dragged.current = true)}
          onDragEnd={() => setTimeout(() => (dragged.current = false), 0)}
          onClickCapture={(e) => {
            if (dragged.current) {
              e.preventDefault();
              e.stopPropagation();
            }
          }}
          style={{ x }}
          className={`flex w-max gap-4 ${bounds.left < 0 ? "cursor-grab active:cursor-grabbing" : ""}`}
          data-cursor
        >
          {children}
        </m.div>
      </div>
      {bounds.left < 0 && (
        <div className="mt-8 flex gap-2">
          <button
            type="button"
            onClick={() => step(-1)}
            aria-label="Previous"
            className="grid h-12 w-12 place-items-center rounded-full bg-panel-2 transition-transform hover:-translate-y-0.5 hover:bg-panel-3 active:scale-95"
          >
            <ChevronLeft size={20} />
          </button>
          <button
            type="button"
            onClick={() => step(1)}
            aria-label="Next"
            className="grid h-12 w-12 place-items-center rounded-full bg-panel-2 transition-transform hover:-translate-y-0.5 hover:bg-panel-3 active:scale-95"
          >
            <ChevronRight size={20} />
          </button>
        </div>
      )}
    </div>
  );
}
