"use client";

import { useRef, useState } from "react";
import { m } from "motion/react";
import { Check } from "lucide-react";
import { site, type Sport } from "@/content/site";
import { useReveal } from "@/components/ui/useReveal";
import { SportIcon } from "@/components/ui/Icons";
import SectionHead from "./SectionHead";

const TIP = "Coming soon. Follow us to know first";

export default function Sports() {
  const root = useRef<HTMLElement>(null);
  useReveal(root);
  const organised = site.sports.filter((s) => s.status === "organised");
  const soon = site.sports.filter((s) => s.status === "coming_soon");

  return (
    <section id="sports" ref={root} aria-labelledby="sports-title" className="py-28 md:py-40">
      <div className="wrap">
        <SectionHead
          id="sports"
          index="07"
          title="Sports we organise"
          meta="Cricket today. More sports on the way."
          className="mb-14"
        />
        <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 md:gap-4 lg:grid-cols-4">
          {organised.map((s) => (
            <li key={s.id} data-reveal className="sm:col-span-2 lg:row-span-2">
              <OrganisedCard sport={s} />
            </li>
          ))}
          {soon.map((s) => (
            <li key={s.id} data-reveal>
              <SoonCard sport={s} />
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

function OrganisedCard({ sport }: { sport: Sport }) {
  return (
    <article className="group relative flex h-full min-h-[340px] flex-col justify-between overflow-hidden rounded-sm bg-papaya p-7 text-papaya-ink transition-transform duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] hover:-translate-y-1 md:p-9">
      <div className="flex items-start justify-between">
        <SportIcon name={sport.icon} size={56} className="transition-transform duration-500 group-hover:-rotate-12" />
        <span className="inline-flex items-center gap-1.5 rounded-full bg-papaya-ink px-3 py-1.5 text-xs font-bold tracking-wider text-papaya uppercase">
          <Check size={14} aria-hidden /> Organised
        </span>
      </div>
      <div>
        <h3 className="display text-[clamp(4rem,10vw,8rem)]">{sport.name}</h3>
        {sport.format && <p className="mt-3 text-lg font-semibold">{sport.format}</p>}
      </div>
    </article>
  );
}

/**
 * Dimmed, striped, with a ribbon. Hover shakes it once and shows the tooltip;
 * keyboard focus and a tap show the tooltip too.
 */
function SoonCard({ sport }: { sport: Sport }) {
  const [tip, setTip] = useState(false);
  const tipId = `tip-${sport.id}`;
  return (
    <m.article
      tabIndex={0}
      aria-describedby={tipId}
      onHoverStart={() => setTip(true)}
      onHoverEnd={() => setTip(false)}
      onFocus={() => setTip(true)}
      onBlur={() => setTip(false)}
      onTap={() => setTip((t) => !t)}
      whileHover={{ x: [0, -4, 4, -3, 3, 0], transition: { duration: 0.4 } }}
      className="stripes relative flex min-h-[200px] flex-col justify-between overflow-hidden rounded-sm bg-panel p-6 shadow-[inset_0_0_0_1px_rgb(236_237_239/0.08)] outline-offset-4"
      data-cursor
    >
      {/* ribbon */}
      <span
        aria-hidden="true"
        className="absolute top-5 -right-10 w-40 rotate-45 bg-steel py-1 text-center text-[0.65rem] font-bold tracking-[0.16em] text-ground uppercase"
      >
        Coming soon
      </span>
      <SportIcon name={sport.icon} size={36} className="text-dim" />
      <div>
        <h3 className="display text-5xl text-steel/45">{sport.name}</h3>
        <p className="sr-only">Coming soon</p>
      </div>
      <m.span
        id={tipId}
        role="tooltip"
        initial={false}
        animate={tip ? { opacity: 1, y: 0 } : { opacity: 0, y: 6 }}
        transition={{ duration: 0.18 }}
        className="pointer-events-none absolute top-4 right-16 left-4 rounded-sm bg-steel px-3 py-2 text-sm font-semibold text-ground"
      >
        {TIP}
      </m.span>
    </m.article>
  );
}
