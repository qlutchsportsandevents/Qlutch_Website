"use client";

import { useEffect, useRef, useState } from "react";
import { MessageCircle, Pause, Play } from "lucide-react";
import { site } from "@/content/site";
import { MQ } from "@/lib/gsap";
import { useReveal } from "@/components/ui/useReveal";
import { Pictogram } from "@/components/ui/Pictograms";
import SectionHead from "./SectionHead";

/** How far the figures sit from the middle, as a share of the wheel's width. */
const RADIUS = 38;

/** Seconds each reason stays in the middle: the wheel turns one place in this time. */
const SECONDS_EACH = 7;
/** Seconds a picked figure rests at the top before the wheel moves on. */
const REST = 4;

/**
 * Why choose Qlutch: a turning cricket field. Each reason is a sport figure on the boundary
 * rope, and the wheel never stops gliding round. Whichever figure is nearest the top lights
 * up, and its words fill the middle; the words themselves stay still so they can be read.
 * It eases to a stop under a mouse or keyboard focus, rests while off screen, and has a
 * Pause button. Picking a figure glides it to the top.
 * Reduced motion: it never turns by itself; picking a figure swaps the words at once.
 */
export default function WhyUs() {
  const root = useRef<HTMLElement>(null);
  const wheel = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [visible, setVisible] = useState(false);
  /** Everything the frame loop reads and writes, kept out of React so frames don't re-render. */
  const motion = useRef({ angle: 0, speed: 0, held: false, target: null as number | null, rest: 0 });
  useReveal(root);

  useEffect(() => {
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting), { threshold: 0.35 });
    if (wheel.current) io.observe(wheel.current);
    return () => io.disconnect();
  }, []);

  const { whyUs, brand } = site;
  const { reasons } = whyUs;
  const n = reasons.length;
  const step = 360 / n;

  useEffect(() => {
    if (!visible) return;
    const calm = !window.matchMedia(MQ.motion).matches;
    let frame = 0;
    let last = performance.now();
    const tick = (now: number) => {
      const s = motion.current;
      const dt = Math.min((now - last) / 1000, 0.1);
      last = now;
      if (s.target !== null) {
        // Gliding a picked figure to the top.
        s.speed = 0;
        s.angle = calm ? s.target : s.angle + (s.target - s.angle) * (1 - Math.exp(-dt * 5));
        if (Math.abs(s.target - s.angle) < 0.1) {
          s.angle = s.target;
          s.target = null;
          s.rest = REST;
        }
      } else {
        s.rest = Math.max(0, s.rest - dt);
        const go = playing && !calm && !s.held && s.rest === 0;
        // Ease up to speed and back down, so it never jerks.
        s.speed += ((go ? step / SECONDS_EACH : 0) - s.speed) * (1 - Math.exp(-dt * 4));
        s.angle += s.speed * dt;
        setActive(Math.round(s.angle / step) % n);
      }
      wheel.current?.style.setProperty("--turn", `${s.angle.toFixed(3)}deg`);
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [visible, playing, step, n]);

  /** Bring a figure to the top the short way round. */
  const pick = (i: number) => {
    const s = motion.current;
    const full = n * step;
    let d = (((i * step - s.angle) % full) + full) % full;
    if (d > full / 2) d -= full;
    // Never below zero, so the reason nearest the top is a plain remainder.
    if (s.angle + d < 0) s.angle += full;
    s.target = s.angle + d;
    setActive(i);
  };
  const hold = (held: boolean) => {
    motion.current.held = held;
  };

  return (
    <section id="why-us" ref={root} aria-labelledby="why-us-title" className="overflow-hidden bg-panel py-28 md:py-40 lg:py-10">
      <div className="wrap">
        <div className="grid gap-y-10 lg:gap-y-6 lg:grid-cols-12 lg:grid-rows-[1fr_auto_auto_1fr] lg:gap-x-12">
          <SectionHead
            id="why-us"
            title={
              <>
                Why choose <span className="text-papaya">Qlutch</span>
              </>
            }
            meta="For companies, teams and anyone who wants to play."
            className="lg:col-span-5 lg:row-start-2"
          />

          <div data-reveal className="lg:col-span-7 lg:col-start-6 lg:row-span-4 lg:row-start-1">
            <div
              ref={wheel}
              onPointerEnter={(e) => e.pointerType === "mouse" && hold(true)}
              onPointerLeave={() => hold(false)}
              onFocus={(e) => e.target.matches(":focus-visible") && hold(true)}
              onBlur={() => hold(false)}
              className={`why-wheel @container relative mx-auto aspect-square w-[min(100%,40rem)] lg:mr-0 lg:w-[min(100%,40rem,100svh-10.5rem)] ${visible ? "is-live" : ""}`}
            >
              {/* The field: outfield, boundary rope, inner circle */}
              <svg viewBox="0 0 100 100" aria-hidden="true" className="absolute inset-0 h-full w-full" fill="none">
                <circle cx="50" cy="50" r={RADIUS} className="fill-ground" />
                <circle cx="50" cy="50" r={RADIUS} className="why-rope stroke-steel/50" strokeWidth="0.9" strokeDasharray="2.4 1.1" />
                <circle cx="50" cy="50" r="27" className="stroke-steel/15" strokeWidth="0.3" strokeDasharray="1.2 1.2" />
              </svg>

              {/* The words in the middle */}
              <div className="absolute inset-[23%] grid place-items-center text-center">
                {reasons.map((r, i) => (
                  <h3
                    key={r.title}
                    data-on={i === active}
                    className="why-words display text-[9.4cqi] leading-[0.98] text-balance [grid-area:1/1]"
                  >
                    {r.title}
                  </h3>
                ))}
              </div>

              {/* The figures on the rope */}
              <div className="why-turn pointer-events-none absolute inset-0">
                {reasons.map((r, i) => {
                  const a = ((-i * step - 90) * Math.PI) / 180;
                  const on = i === active;
                  return (
                    <div
                      key={r.short}
                      className="absolute h-[18cqi] w-[18cqi] -translate-x-1/2 -translate-y-1/2"
                      style={{
                        left: `${(50 + RADIUS * Math.cos(a)).toFixed(3)}%`,
                        top: `${(50 + RADIUS * Math.sin(a)).toFixed(3)}%`,
                      }}
                    >
                      <button
                        type="button"
                        aria-pressed={on}
                        aria-label={r.title}
                        onClick={() => pick(i)}
                        className="why-upright pointer-events-auto relative block h-full w-full rounded-full"
                      >
                        <span
                          className={`why-disc grid h-full w-full place-items-center rounded-full ${
                            on ? "bg-papaya text-papaya-ink" : "bg-panel-3 text-steel"
                          }`}
                        >
                          <span className="block h-[64%]">
                            <Pictogram name={r.figure} />
                          </span>
                        </span>
                        <span
                          aria-hidden="true"
                          className={`absolute top-[calc(90%+0.375rem)] left-1/2 -translate-x-1/2 rounded-full bg-panel-2 px-2.5 py-0.5 text-[max(0.8125rem,2.6cqi)] font-semibold whitespace-nowrap text-muted transition-opacity duration-300 ${
                            on ? "opacity-0" : ""
                          }`}
                        >
                          {r.short}
                        </span>
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          {/* What the reason at the top means */}
          <div className="lg:col-span-5 lg:row-start-3">
            <div className="grid">
              {reasons.map((r, i) => (
                <p
                  key={r.title}
                  data-on={i === active}
                  className="why-words max-w-xl text-lg leading-relaxed [grid-area:1/1] md:text-xl"
                >
                  {r.text}
                </p>
              ))}
            </div>
            <button
              type="button"
              onClick={() => setPlaying((p) => !p)}
              className="mt-4 inline-flex min-h-11 items-center gap-2.5 text-[0.9375rem] font-semibold text-muted transition-colors hover:text-steel motion-reduce:hidden"
            >
              {playing ? <Pause size={16} aria-hidden /> : <Play size={16} aria-hidden />}
              {playing ? "Pause" : "Play"}
              <span className="sr-only"> the turning wheel</span>
            </button>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-6 border-t border-line pt-7">
              <p data-reveal className="display text-[clamp(2.25rem,2.7vw,2.75rem)]">
                {whyUs.closing.map((l, i) => (
                  <span key={l} className={`block ${i ? "text-papaya" : ""}`}>
                    {l}
                  </span>
                ))}
              </p>
              {brand.whatsappIdeaUrl && (
                <a data-reveal href={brand.whatsappIdeaUrl} target="_blank" rel="noopener noreferrer" className="btn btn-primary w-full sm:w-fit">
                  <MessageCircle size={18} aria-hidden />
                  Tell us your idea
                </a>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
