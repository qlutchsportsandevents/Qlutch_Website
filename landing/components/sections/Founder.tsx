"use client";

import { useRef, useState } from "react";
import Image from "next/image";
import { m, useMotionValue, useSpring, useTransform } from "motion/react";
import { site, type TeamMember } from "@/content/site";
import { useReveal } from "@/components/ui/useReveal";
import SectionHead from "./SectionHead";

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

  const { founder } = site;
  return (
    <section id="founder" ref={root} aria-labelledby="founder-title" className="bg-panel py-28 md:py-40">
      <div className="wrap grid items-center gap-14 lg:grid-cols-12 lg:gap-16">
        <div data-reveal data-founder className="lg:col-span-5 lg:self-start" style={{ perspective: 1000 }}>
          <m.div
            ref={frame}
            onPointerMove={onMove}
            onPointerLeave={() => {
              px.set(0);
              py.set(0);
            }}
            style={{ rotateX: rotX, rotateY: rotY }}
            className="relative overflow-hidden rounded-sm bg-panel-2 panel-edge"
          >
            {/* The frame takes the photo's own shape, so none of it is cropped. */}
            {founder.photo ? (
              <Image
                src={founder.photo}
                alt={`${founder.fullName}, founder of Qlutch, in his playing kit`}
                width={900}
                height={1353}
                sizes="(min-width: 1024px) 40vw, 92vw"
                className="block h-auto w-full"
              />
            ) : (
              <div className="placeholder grid aspect-[4/5] place-items-center">
                <p className="max-w-[16rem] px-6 text-center text-sm text-muted">
                  Photo of {founder.name} coming soon
                </p>
              </div>
            )}
            {/* name plate, under the photo rather than over it */}
            <div className="flex items-end justify-between gap-4 bg-ground px-5 py-4">
              <span className="display text-3xl">{founder.fullName}</span>
              <span className="text-sm text-muted">{founder.role}</span>
            </div>
          </m.div>
        </div>

        <div data-founder className="lg:col-span-7">
          <SectionHead
            id="founder"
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
            {founder.facts.map((f, i) => (
              <div key={f.k} data-reveal className={`border-b border-line py-5 sm:border-b-0 ${i ? "sm:border-l sm:pl-6" : ""}`}>
                <dt className="label text-muted">{f.k}</dt>
                <dd className="mt-2 font-semibold">{f.v}</dd>
              </div>
            ))}
          </dl>

          <figure data-reveal className="mt-10">
            {founder.quote ? (
              <>
                <blockquote className="display border-l-[3px] border-papaya pl-6 text-[clamp(2.5rem,5vw,4rem)]">
                  <span aria-hidden="true" className="text-papaya">“</span>
                  {founder.quote}
                  <span aria-hidden="true" className="text-papaya">”</span>
                </blockquote>
                <figcaption className="mt-4 pl-7 text-base text-muted">{founder.fullName}, founder</figcaption>
              </>
            ) : null}
          </figure>
        </div>

        {/* The team */}
        <div data-team className="lg:col-span-12">
          <h3 data-reveal className="text-2xl font-bold tracking-tight md:text-[1.75rem]">
            The team
          </h3>
          <ul className="mt-8 grid grid-cols-2 gap-x-3 gap-y-8 sm:grid-cols-3 md:gap-x-4 lg:grid-cols-6">
            {site.team.map((p) => (
              <li key={p.name} data-reveal>
                <TeamCard person={p} />
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}

const initials = (name: string) =>
  name
    .split(/\s+/)
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

/**
 * Square photo that turns over on hover (or a tap on touch screens) to show what the person does.
 * Name and role also sit in small type under the card, so nothing is hidden behind the flip.
 */
function TeamCard({ person }: { person: TeamMember }) {
  const [flipped, setFlipped] = useState(false);
  return (
    <figure className="group">
      <div
        className="flip aspect-square cursor-pointer"
        data-flipped={flipped}
        data-cursor
        onClick={() => setFlipped((f) => !f)}
        onMouseLeave={() => setFlipped(false)}
        aria-hidden="true"
      >
        <div className="flip-inner relative h-full w-full">
          {/* front: photo, or initials until one is added */}
          <div className="flip-face absolute inset-0 overflow-hidden rounded-sm bg-panel-2 panel-edge">
            {person.photo ? (
              <Image src={person.photo} alt="" fill sizes="(min-width: 1024px) 16vw, (min-width: 640px) 31vw, 46vw" className="object-cover" />
            ) : (
              <div className="stripes grid h-full place-items-center">
                <span className="display text-6xl text-steel/25 md:text-7xl">{initials(person.name)}</span>
              </div>
            )}
          </div>
          {/* back: what they do */}
          <div className="flip-face flip-back absolute inset-0 flex flex-col justify-between rounded-sm bg-papaya p-4 text-papaya-ink md:p-5">
            <span className="display text-2xl leading-none md:text-3xl">{person.name}</span>
            <span className="text-sm leading-snug font-semibold md:text-[0.95rem]">{person.role}</span>
          </div>
        </div>
      </div>
      <figcaption className="mt-3">
        <span className="block text-[0.9375rem] font-semibold transition-colors group-hover:text-papaya">{person.name}</span>
        <span className="mt-1 block text-[0.8125rem] leading-snug text-muted">{person.role}</span>
      </figcaption>
    </figure>
  );
}
