"use client";

import { useRef } from "react";
import { site } from "@/content/site";
import { gsap, MQ, useGSAP } from "@/lib/gsap";
import { useReveal } from "@/components/ui/useReveal";
import SectionHead from "./SectionHead";

/** Who Qlutch is. Each paragraph lights up as it scrolls through. */
export default function About() {
  const root = useRef<HTMLElement>(null);
  useReveal(root);

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(MQ.motion, () => {
        gsap.utils.toArray<HTMLElement>(".about-line").forEach((line) => {
          gsap.fromTo(
            line,
            // Starts at the muted grey, so it is readable before the scrub finishes.
            { color: "#a3a5a9", y: 30 },
            {
              color: "#ecedef",
              y: 0,
              ease: "none",
              scrollTrigger: { trigger: line, start: "top 88%", end: "top 52%", scrub: 0.6 },
            },
          );
        });
      });
    },
    { scope: root },
  );

  const { about } = site;
  return (
    <section id="about" ref={root} aria-labelledby="about-title" className="py-28 md:py-40">
      <div className="wrap grid gap-16 lg:grid-cols-12">
        <SectionHead
          id="about"
          title={about.heading}
          meta="About Qlutch"
          className="lg:col-span-12"
        />
        {/* First paragraph is the lead; the rest read as body text at a comfortable measure. */}
        <div className="space-y-6 lg:col-span-9">
          {about.lines.map((l, i) =>
            i === 0 ? (
              <p key={l} className="about-line max-w-[34em] text-[clamp(1.25rem,1.9vw,1.6rem)] leading-[1.45] font-medium">
                {l}
              </p>
            ) : (
              <p key={l} data-reveal className="max-w-[40em] text-[1.0625rem] leading-[1.7] text-muted md:text-lg">
                {l}
              </p>
            ),
          )}
        </div>
        {/* What we do: the two kinds of work */}
        <ul className="grid gap-3 md:grid-cols-2 md:gap-4 lg:col-span-12">
          {about.offers.map((o, i) => (
            <li
              key={o.title}
              data-reveal
              className="group panel-edge relative overflow-hidden rounded-sm bg-panel p-7 transition-transform duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] hover:-translate-y-1 md:p-9"
            >
              <span aria-hidden="true" className="absolute top-0 left-0 h-[3px] w-full origin-left scale-x-0 bg-papaya transition-transform duration-500 group-hover:scale-x-100" />
              <p className="text-sm font-semibold text-papaya tabular-nums">0{i + 1}</p>
              <h3 className="mt-4 text-2xl font-bold tracking-tight md:text-[2rem]">{o.title}</h3>
              <p className="mt-4 max-w-lg text-lg leading-relaxed text-muted">{o.text}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
