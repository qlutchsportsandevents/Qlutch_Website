"use client";

import { useRef } from "react";
import { site } from "@/content/site";
import { gsap, MQ, ScrollTrigger, useGSAP } from "@/lib/gsap";
import { Pictogram } from "@/components/ui/Pictograms";

/**
 * Infinite orange strip of words and moving sport figures (batsman, bowler, smash, kick, spike).
 * Scrolling down runs it left, scrolling up runs it right, and a fast scroll gives it a kick.
 * Reduced motion: the strip and the figures stand still.
 */
export default function Marquee() {
  const root = useRef<HTMLDivElement>(null);
  const track = useRef<HTMLDivElement>(null);

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(MQ.motion, () => {
        // Track holds two identical halves; moving -50% then wrapping is seamless.
        const loop = gsap.to(track.current, { xPercent: -50, duration: 40, ease: "none", repeat: -1 });
        // Start deep into the repeats so playing backwards (scrolling up) never hits time 0.
        loop.totalTime(loop.duration() * 500);
        const st = ScrollTrigger.create({
          trigger: root.current,
          start: "top bottom",
          end: "bottom top",
          onUpdate(self) {
            const dir = self.direction;
            const boost = Math.min(4, 1 + Math.abs(self.getVelocity()) / 600);
            gsap.to(loop, { timeScale: dir * boost, duration: 0.2, overwrite: true });
            gsap.to(loop, { timeScale: dir, duration: 1, delay: 0.2, ease: "power2.out" });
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
              <li key={`${half}-${i}`} className="flex items-center py-4 md:py-5">
                <span className="display px-6 text-4xl whitespace-nowrap md:px-10 md:text-6xl">{item.text}</span>
                <span className="block h-16 md:h-[6.5rem]">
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
