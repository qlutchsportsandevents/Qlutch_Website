"use client";

import { useRef } from "react";
import { site, type Sport } from "@/content/site";
import { useReveal } from "@/components/ui/useReveal";
import { SportIcon } from "@/components/ui/Icons";
import SectionHead from "./SectionHead";

export default function Sports() {
  const root = useRef<HTMLElement>(null);
  useReveal(root);
  const [lead, ...rest] = site.sports.filter((s) => s.status === "organised");

  return (
    <section id="sports" ref={root} aria-labelledby="sports-title" className="py-28 max-sm:pt-16 max-sm:pb-20 md:py-40">
      <div className="wrap">
        <SectionHead
          id="sports"
          title="Sports we organise"
          meta="Tournaments and corporate events across five sports."
          className="mb-14 max-sm:mb-8"
        />
        <ul className="grid grid-cols-1 gap-3 max-sm:grid-cols-2 sm:grid-cols-2 md:gap-4 lg:grid-cols-4">
          {lead && (
            <li data-reveal className="max-sm:col-span-2 sm:col-span-2 lg:row-span-2">
              <OrganisedCard sport={lead} large />
            </li>
          )}
          {rest.map((s) => (
            <li key={s.id} data-reveal>
              <OrganisedCard sport={s} />
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

/** The first sport gets the big tile; the rest share the same papaya card at a smaller size.
 * On phones all five fit one screen: a papaya strip for the first, dark tiles two by two for the rest. */
function OrganisedCard({ sport, large = false }: { sport: Sport; large?: boolean }) {
  return (
    <article
      className={`group @container relative flex h-full ${large ? "min-h-[340px] p-7 max-sm:min-h-[116px] md:p-9" : "min-h-[200px] p-6 max-sm:min-h-[116px] max-sm:bg-panel-2 max-sm:text-steel"} flex-col justify-between overflow-hidden rounded-sm bg-papaya text-papaya-ink max-sm:p-4 transition-transform duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] hover:-translate-y-1`}
    >
      <SportIcon name={sport.icon} size={large ? 56 : 36} className="transition-transform duration-500 max-sm:size-8 group-hover:-rotate-12" />
      <div>
        <h3 className={`display ${large ? "text-[clamp(4rem,10vw,8rem)] max-sm:text-3xl" : "text-[clamp(1.75rem,19cqi,3rem)] max-sm:text-[clamp(1.25rem,19cqi,1.75rem)]"}`}>{sport.name}</h3>
        {sport.format && <p className="mt-3 text-lg font-semibold">{sport.format}</p>}
      </div>
    </article>
  );
}
