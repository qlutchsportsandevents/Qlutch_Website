"use client";

import { useRef } from "react";
import { site } from "@/content/site";
import { gsap, MQ, useGSAP } from "@/lib/gsap";
import { useReveal } from "@/components/ui/useReveal";
import { sectionIndex } from "@/components/chrome/sections";

/**
 * Desktop with a mouse: the section pins and the timeline slides sideways as you scroll.
 * Touch and reduced motion: the same steps stacked vertically, no scroll-jacking.
 */
export default function Vision() {
  const root = useRef<HTMLElement>(null);
  const track = useRef<HTMLOListElement>(null);
  useReveal(root);

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(MQ.desktopMotion, () => {
        const el = track.current!;
        const distance = () => el.scrollWidth - window.innerWidth;
        const tween = gsap.to(el, {
          x: () => -distance(),
          ease: "none",
          scrollTrigger: {
            trigger: root.current,
            start: "top top",
            end: () => `+=${distance()}`,
            pin: true,
            scrub: 0.8,
            invalidateOnRefresh: true,
            anticipatePin: 1,
          },
        });
        gsap.fromTo(".vision-progress", { scaleX: 0 }, {
          scaleX: 1,
          ease: "none",
          scrollTrigger: { trigger: root.current, start: "top top", end: () => `+=${distance()}`, scrub: 0.8 },
        });
        // Each step's number lights up as it passes the middle of the screen.
        gsap.utils.toArray<HTMLElement>(".vision-step").forEach((step) => {
          gsap.fromTo(step.querySelector(".vision-phase"), { color: "#7c7f84" }, {
            color: "#ff6a13",
            scrollTrigger: {
              trigger: step,
              containerAnimation: tween,
              start: "left 65%",
              toggleActions: "play none none reverse",
            },
          });
        });
      });
    },
    { scope: root },
  );

  return (
    <section
      id="vision"
      ref={root}
      aria-labelledby="vision-title"
      className="relative overflow-hidden bg-panel py-28 md:py-40 hjack:flex hjack:h-[100svh] hjack:flex-col hjack:justify-center hjack:py-0"
    >
      <div className="wrap mb-14 flex flex-col gap-5 lg:mb-16">
        <h2 id="vision-title" data-reveal className="display text-[clamp(2.5rem,5.5vw,4.75rem)]">
          Where Qlutch goes next
        </h2>
        <p data-reveal className="flex items-baseline gap-3 text-lg text-muted">
          <span className="font-semibold text-papaya tabular-nums">{sectionIndex("vision")}</span>
          Future vision
        </p>
      </div>

      <ol
        ref={track}
        className="wrap relative flex flex-col gap-0 hjack:w-max hjack:max-w-none hjack:flex-row hjack:pr-[10vw]"
      >
        {site.vision.map((step, i) => (
          <li
            key={step.phase}
            data-reveal
            className="vision-step relative border-l border-line pb-14 pl-8 last:pb-0 hjack:w-[52vw] hjack:shrink-0 hjack:border-t hjack:border-l-0 hjack:pt-10 hjack:pr-16 hjack:pb-0 hjack:pl-0"
          >
            <span
              aria-hidden="true"
              className="absolute top-1 -left-[5px] h-[9px] w-[9px] rounded-full bg-papaya hjack:-top-[5px] hjack:left-0"
            />
            <p className="vision-phase display text-[clamp(3.5rem,7vw,7rem)] text-papaya">{step.phase}</p>
            <h3 className="mt-4 text-2xl font-bold tracking-tight md:text-4xl">{step.title}</h3>
            <ul className="mt-5 space-y-2 text-lg text-muted">
              {step.points.map((p) => (
                <li key={p} className="flex gap-3">
                  <span aria-hidden="true" className="mt-[0.7em] h-px w-4 shrink-0 bg-dim" />
                  {p}
                </li>
              ))}
            </ul>
            <span className="sr-only">Step {i + 1} of {site.vision.length}</span>
          </li>
        ))}
      </ol>

      <div aria-hidden="true" className="wrap mt-14 hidden hjack:block">
        <span className="block h-px w-full bg-line">
          <span className="vision-progress block h-full w-full origin-left bg-papaya" />
        </span>
      </div>
    </section>
  );
}
