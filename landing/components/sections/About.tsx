"use client";

import { useRef } from "react";
import { site } from "@/content/site";
import { gsap, MQ, useGSAP } from "@/lib/gsap";
import { useReveal } from "@/components/ui/useReveal";
import SectionHead from "./SectionHead";

/** Who Qlutch is. The paragraph lights up line by line as it scrolls through. */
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
            // Starts at the dim grey (4.9:1, still AA) rather than near-transparent.
            { color: "#7c7f84", y: 30 },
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
          index="01"
          title={about.heading}
          meta="About Qlutch"
          className="lg:col-span-12"
        />
        <div className="lg:col-span-8">
          {about.lines.map((l) => (
            <p key={l} className="about-line text-[clamp(1.6rem,3.6vw,3rem)] leading-[1.15] font-semibold tracking-tight">
              {l}
            </p>
          ))}
        </div>
        <div className="lg:col-span-4 lg:pt-3">
          <h3 className="label mb-5 text-dim">We handle</h3>
          <ul className="border-t border-line">
            {about.handles.map((h, i) => (
              <li key={h} data-reveal className="group flex items-center justify-between border-b border-line py-4">
                <span className="text-lg font-medium transition-transform duration-300 group-hover:translate-x-1.5">{h}</span>
                <span className="text-sm text-dim tabular-nums">0{i + 1}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
