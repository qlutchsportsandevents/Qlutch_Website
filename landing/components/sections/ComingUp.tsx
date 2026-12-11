"use client";

import { useRef } from "react";
import { ArrowUpRight, MessageCircle } from "lucide-react";
import { site } from "@/content/site";
import { useReveal } from "@/components/ui/useReveal";
import SectionHead from "./SectionHead";

/** Upcoming tournaments and corporate events, as a fixtures list. */
export default function ComingUp() {
  const root = useRef<HTMLElement>(null);
  useReveal(root);
  const { fixtures, brand } = site;

  return (
    <section id="coming-up" ref={root} aria-labelledby="coming-up-title" className="bg-panel py-28 md:py-40">
      <div className="wrap">
        <SectionHead
          id="coming-up"
          title="Coming up"
          meta="Open tournaments and corporate events on the calendar."
          className="mb-14"
        />
        <ol className="border-t border-line">
          {fixtures.map((f, i) => (
            <li
              key={`${f.when}-${f.title}`}
              data-reveal
              className="group relative grid gap-2 border-b border-line py-7 transition-colors duration-300 hover:bg-panel-2/60 md:grid-cols-[3rem_11rem_1fr_auto] md:items-center md:gap-8 md:px-4"
            >
              <span aria-hidden="true" className="absolute top-0 bottom-0 left-0 w-[3px] origin-top scale-y-0 bg-papaya transition-transform duration-300 group-hover:scale-y-100" />
              <span className="hidden text-sm text-dim tabular-nums md:block">0{i + 1}</span>
              <span className="label text-papaya">{f.when}</span>
              <div>
                <h3 className="text-xl font-bold tracking-tight md:text-2xl">{f.title}</h3>
                <p className="mt-1 text-muted">{f.detail}</p>
              </div>
              <span
                className={`w-fit rounded-full px-3 py-1 text-xs font-bold tracking-wider uppercase ${
                  f.kind === "corporate" ? "bg-steel text-ground" : "bg-papaya text-papaya-ink"
                }`}
              >
                {f.kind === "corporate" ? "Corporate" : "Open to teams"}
              </span>
            </li>
          ))}
        </ol>
        <p data-reveal className="mt-10 flex flex-col gap-3 text-lg text-muted sm:flex-row sm:items-center sm:gap-6">
          Want your team in, or an event for your company?
          <a href={brand.registerUrl} target="_blank" rel="noopener noreferrer" className="btn btn-primary w-fit">
            Message us on Instagram
            <ArrowUpRight size={18} className="btn-icon" aria-hidden />
          </a>
          {brand.whatsappRegisterUrl && (
            <a href={brand.whatsappRegisterUrl} target="_blank" rel="noopener noreferrer" className="btn btn-ghost w-fit">
              <MessageCircle size={18} aria-hidden />
              WhatsApp us
            </a>
          )}
        </p>
      </div>
    </section>
  );
}
