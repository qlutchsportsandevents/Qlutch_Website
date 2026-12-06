"use client";

import { useRef } from "react";
import Image from "next/image";
import { m, useMotionValue, useSpring, useTransform } from "motion/react";
import { Quote } from "lucide-react";
import { site } from "@/content/site";
import { gsap, MQ, useGSAP } from "@/lib/gsap";
import { useReveal } from "@/components/ui/useReveal";
import SectionHead from "./SectionHead";

const FACTS = [
  { k: "Plays", v: "State and TNCA league cricket" },
  { k: "Bowls", v: "Left-arm spin" },
  { k: "From", v: "Chennai" },
];

export default function Founder() {
  const root = useRef<HTMLElement>(null);
  const frame = useRef<HTMLDivElement>(null);
  useReveal(root);

  // Pointer tilt (mouse only; Motion's reducedMotion="user" keeps it still for reduced motion)
  const px = useMotionValue(0);
  const py = useMotionValue(0);
  const rotX = useSpring(useTransform(py, [-0.5, 0.5], [6, -6]), { stiffness: 150, damping: 18 });
  const rotY = useSpring(useTransform(px, [-0.5, 0.5], [-8, 8]), { stiffness: 150, damping: 18 });

  const onMove = (e: React.PointerEvent) => {
    if (e.pointerType !== "mouse" || !frame.current) return;
    const r = frame.current.getBoundingClientRect();
    px.set((e.clientX - r.left) / r.width - 0.5);
    py.set((e.clientY - r.top) / r.height - 0.5);
  };

  // Scroll parallax on the picture inside the frame.
  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(MQ.motion, () => {
        gsap.fromTo(
          ".founder-img",
          { yPercent: -8 },
          {
            yPercent: 8,
            ease: "none",
            scrollTrigger: { trigger: frame.current, start: "top bottom", end: "bottom top", scrub: true },
          },
        );
      });
    },
    { scope: root },
  );

  const { founder } = site;
  return (
    <section id="founder" ref={root} aria-labelledby="founder-title" className="bg-panel py-28 md:py-40">
      <div className="wrap grid items-center gap-14 lg:grid-cols-12 lg:gap-16">
        <div data-reveal className="lg:col-span-5" style={{ perspective: 1000 }}>
          <m.div
            ref={frame}
            onPointerMove={onMove}
            onPointerLeave={() => {
              px.set(0);
              py.set(0);
            }}
            style={{ rotateX: rotX, rotateY: rotY }}
            className="relative aspect-[4/5] overflow-hidden rounded-sm bg-panel-2 panel-edge"
          >
            {founder.photo ? (
              <div className="founder-img absolute -inset-y-[10%] inset-x-0">
                <Image
                  src={founder.photo}
                  alt={`${founder.name}, founder of Qlutch`}
                  fill
                  sizes="(min-width: 1024px) 40vw, 92vw"
                  className="object-cover"
                />
              </div>
            ) : (
              <div className="founder-img placeholder absolute -inset-y-[10%] inset-x-0 grid place-items-center">
                <p className="max-w-[16rem] px-6 text-center text-sm text-muted">
                  <span className="label mb-2 block text-papaya">Placeholder</span>
                  Photo of {founder.name}. Add it in content/site.ts → founder.photo
                </p>
              </div>
            )}
            {/* name plate */}
            <div className="absolute inset-x-0 bottom-0 flex items-end justify-between bg-ground/70 px-5 py-4 backdrop-blur-md">
              <span className="display text-3xl">{founder.name}</span>
              <span className="text-sm text-muted">{founder.role}</span>
            </div>
          </m.div>
        </div>

        <div className="lg:col-span-7">
          <SectionHead
            id="founder"
            index="02"
            title={
              <>
                Run by a <span className="text-papaya">cricketer</span>
              </>
            }
            meta="About the founder"
          />
          <div className="mt-10 space-y-5 text-lg leading-relaxed text-muted md:text-xl">
            {founder.bio.map((p) => (
              <p key={p} data-reveal>
                {p}
              </p>
            ))}
          </div>

          <dl className="mt-10 grid grid-cols-1 border-t border-line sm:grid-cols-3">
            {FACTS.map((f, i) => (
              <div key={f.k} data-reveal className={`border-b border-line py-5 sm:border-b-0 ${i ? "sm:border-l sm:pl-6" : ""}`}>
                <dt className="label text-dim">{f.k}</dt>
                <dd className="mt-2 font-semibold">{f.v}</dd>
              </div>
            ))}
          </dl>

          <figure data-reveal className="mt-10">
            {founder.quote ? (
              <>
                <blockquote className="border-l-2 border-papaya pl-6 text-2xl leading-snug font-semibold md:text-3xl">
                  “{founder.quote}”
                </blockquote>
                <figcaption className="mt-4 pl-6 text-base text-muted">{founder.name}</figcaption>
              </>
            ) : (
              <div className="placeholder flex items-start gap-4 rounded-sm p-6">
                <Quote size={22} className="mt-0.5 shrink-0 text-papaya" aria-hidden />
                <p className="text-muted">
                  <span className="label mb-1 block text-papaya">Placeholder</span>
                  Founder quote to be provided. Add {founder.name}&rsquo;s own words in content/site.ts → founder.quote
                </p>
              </div>
            )}
          </figure>
        </div>
      </div>
    </section>
  );
}
