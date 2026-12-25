"use client";

import { useRef } from "react";
import { site } from "@/content/site";
import { gsap, MQ, ScrollTrigger, useGSAP } from "@/lib/gsap";
import { Pictogram } from "@/components/ui/Pictograms";

/**
 * Infinite orange strip of words and moving sport figures (batsman, bowler, smash, kick, spike).
 * It drifts left at a calm, fixed reading speed (px per second, so wide and narrow screens
 * feel the same); scrolling eases it a little faster, then it settles back. It never reverses.
 * Reduced motion: it still drifts (the team's choice), but slower and without the scroll boost.
 */
export default function Marquee() {
  const root = useRef<HTMLDivElement>(null);
  const track = useRef<HTMLDivElement>(null);

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add({ motion: MQ.motion, reduce: MQ.reduce }, (ctx) => {
        const calm = !!ctx.conditions?.reduce;
        // Track holds two identical halves; moving -50% then wrapping is seamless.
        const half = (track.current?.scrollWidth ?? 0) / 2;
        const speed = calm ? 35 : window.innerWidth < 768 ? 50 : 70; // px per second
        const loop = gsap.to(track.current, {
          xPercent: -50,
          duration: Math.max(20, half / speed),
          ease: "none",
          repeat: -1,
        });
        // Scrolling nudges it faster (at most 1.6x), eased in and out so it never jerks.
        const st = ScrollTrigger.create({
          trigger: root.current,
          start: "top bottom",
          end: "bottom top",
          onUpdate(self) {
            if (calm) return;
            const boost = Math.min(1.6, 1 + Math.abs(self.getVelocity()) / 3000);
            gsap.to(loop, { timeScale: boost, duration: 0.6, ease: "sine.out", overwrite: true });
            gsap.to(loop, { timeScale: 1, duration: 1.6, delay: 0.6, ease: "sine.inOut" });
          },
        });
        // Figures only animate while the strip is on screen.
        const vis = ScrollTrigger.create({
          trigger: root.current,
          start: "top bottom",
          end: "bottom top",
          toggleClass: { targets: root.current, className: "is-live" },
        });
        return () => {
          st.kill();
          vis.kill();
        };
      });
    },
    { scope: root },
  );

  return (
    <div ref={root} className="marquee overflow-hidden border-y border-line bg-papaya text-papaya-ink">
      <p className="sr-only">{site.marquee.map((m) => m.text).join(". ")}</p>
      <div ref={track} aria-hidden="true" className="flex w-max will-change-transform">
        {[0, 1].map((half) => (
          <ul key={half} className="flex shrink-0 items-center">
            {[...site.marquee, ...site.marquee].map((item, i) => (
              <li key={`${half}-${i}`} className="flex items-center py-4 max-sm:py-2 md:py-5">
                <span className="display px-6 text-4xl whitespace-nowrap max-sm:px-5 max-sm:text-2xl md:px-10 md:text-6xl">{item.text}</span>
                <span className="block h-16 max-sm:h-10 md:h-[6.5rem]">
                  <Pictogram name={item.figure} />
                </span>
              </li>
            ))}
          </ul>
        ))}
      </div>
    </div>
  );
}
