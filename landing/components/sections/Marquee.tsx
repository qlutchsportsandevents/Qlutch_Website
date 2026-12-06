"use client";

import { useRef } from "react";
import { site } from "@/content/site";
import { gsap, MQ, ScrollTrigger, useGSAP } from "@/lib/gsap";

/**
 * Infinite strip. Scrolling down runs it left, scrolling up runs it right,
 * and a fast scroll gives it a short kick. Stops completely for reduced motion.
 */
export default function Marquee() {
  const root = useRef<HTMLDivElement>(null);
  const track = useRef<HTMLDivElement>(null);

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(MQ.motion, () => {
        // Track holds two identical halves; moving -50% then wrapping is seamless.
        const loop = gsap.to(track.current, { xPercent: -50, duration: 28, ease: "none", repeat: -1 });
        // Start deep into the repeats so playing backwards (scrolling up) never hits time 0.
        loop.totalTime(loop.duration() * 500);
        let dir = 1;
        const st = ScrollTrigger.create({
          trigger: root.current,
          start: "top bottom",
          end: "bottom top",
          onUpdate(self) {
            dir = self.direction;
            const boost = Math.min(4, 1 + Math.abs(self.getVelocity()) / 600);
            gsap.to(loop, { timeScale: dir * boost, duration: 0.2, overwrite: true });
            gsap.to(loop, { timeScale: dir, duration: 1, delay: 0.2, ease: "power2.out" });
          },
        });
        return () => st.kill();
      });
    },
    { scope: root },
  );

  const items = [...site.marquee, ...site.marquee];

  return (
    <div ref={root} className="overflow-hidden border-y border-line bg-papaya py-5 text-papaya-ink md:py-7">
      <div ref={track} className="flex w-max will-change-transform">
        {[0, 1].map((half) => (
          <ul key={half} aria-hidden={half === 1} className="flex shrink-0 items-center">
            {items.map((item, i) => (
              <li key={`${half}-${i}`} className="display flex items-center text-4xl whitespace-nowrap md:text-6xl">
                <span className="px-6 md:px-10">{item}</span>
                <svg width="18" height="18" viewBox="0 0 20 20" aria-hidden="true" className="shrink-0">
                  <circle cx="10" cy="10" r="8" fill="none" stroke="currentColor" strokeWidth="2" />
                  <path d="M4.5 4.5c2.2 2.6 2.2 8.4 0 11M15.5 4.5c-2.2 2.6-2.2 8.4 0 11" fill="none" stroke="currentColor" strokeWidth="1.6" />
                </svg>
              </li>
            ))}
          </ul>
        ))}
      </div>
    </div>
  );
}
