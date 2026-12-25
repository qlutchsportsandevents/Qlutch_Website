"use client";

import { useRef } from "react";
import { site } from "@/content/site";
import { gsap, MQ, useGSAP } from "@/lib/gsap";
import { useReveal } from "@/components/ui/useReveal";
import { sectionIndex } from "@/components/chrome/sections";

/**
 * Desktop: the section pins and the three pillars come in one at a time as you scroll.
 * Touch / reduced motion: a normal stacked section with a simple reveal.
 */
export default function Goal() {
  const root = useRef<HTMLElement>(null);
  useReveal(root);

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add({ desk: MQ.desktopMotion, motion: MQ.motion }, (ctx) => {
        const { desk, motion } = ctx.conditions as { desk: boolean; motion: boolean };
        const pillars = gsap.utils.toArray<HTMLElement>(".pillar");
        if (!motion) return;
        if (!desk) {
          // Phones, tablets: no pinning, just a staggered entrance.
          gsap.from(pillars, {
            y: 28,
            opacity: 0,
            duration: 0.8,
            ease: "expo.out",
            stagger: 0.08,
            scrollTrigger: { trigger: pillars[0], start: "top 85%", once: true },
          });
          return;
        }
        const tl = gsap.timeline({
          scrollTrigger: {
            trigger: root.current,
            start: "top top",
            end: () => `+=${window.innerHeight * 1.6}`,
            pin: true,
            scrub: 0.6,
            anticipatePin: 1,
          },
        });
        tl.fromTo(".goal-bar", { scaleY: 0 }, { scaleY: 1, ease: "none", duration: pillars.length }, 0);
        pillars.forEach((p, i) => {
          tl.fromTo(
            p,
            { opacity: 0, y: 90 },
            { opacity: 1, y: 0, duration: 0.7, ease: "power3.out" },
            i * 0.95,
          );
          tl.fromTo(p.querySelector(".pillar-num"), { color: "#7c7f84" }, { color: "#ff6a13", duration: 0.3 }, i * 0.95 + 0.4);
        });
      });
    },
    { scope: root },
  );

  const { goal } = site;
  return (
    <section id="goal" ref={root} aria-labelledby="goal-title" className="relative overflow-hidden lg:h-[100svh]">
      <div className="wrap grid h-full gap-14 py-28 md:py-40 lg:grid-cols-12 lg:items-center lg:py-0">
        <div className="lg:col-span-6">
          <h2 id="goal-title" data-reveal className="display text-[clamp(2.5rem,min(5vw,8svh),4.75rem)]">
            {goal.statement}
          </h2>
          <p data-reveal className="mt-6 flex items-baseline gap-3 text-lg text-muted">
            <span className="font-semibold text-papaya tabular-nums max-sm:hidden">{sectionIndex("goal")}</span>
            Our goal
          </p>
          <p data-reveal className="mt-8 max-w-xl text-lg leading-relaxed text-muted">
            {goal.text}
          </p>
        </div>

        <div className="relative lg:col-span-5 lg:col-start-8">
          <span aria-hidden="true" className="absolute top-0 bottom-0 left-0 hidden w-px bg-line lg:block">
            <span className="goal-bar block h-full w-full origin-top bg-papaya" />
          </span>
          <ol className="flex flex-col gap-10 lg:pl-10">
            {goal.pillars.map((p, i) => (
              <li key={p.title} className="pillar border-t border-line pt-6 lg:border-0 lg:pt-0">
                <span className="pillar-num display text-4xl text-papaya lg:text-dim">0{i + 1}</span>
                <h3 className="mt-3 text-2xl font-bold tracking-tight md:text-3xl">{p.title}</h3>
                <p className="mt-2 text-lg text-muted">{p.text}</p>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}
