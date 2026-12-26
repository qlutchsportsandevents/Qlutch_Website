"use client";

import { useRef } from "react";
import { ClipboardList, Mail, MessageCircle } from "lucide-react";
import { site } from "@/content/site";
import { COMPANY_FORM_URL } from "@/lib/app";
import { useReveal } from "@/components/ui/useReveal";
import SectionHead from "./SectionHead";

/** The February inter-corporate tournament, then the other dates on the calendar. */
export default function Corporate() {
  const root = useRef<HTMLElement>(null);
  useReveal(root);
  const { corporate, fixtures, brand } = site;
  const last = corporate.heading.length - 1;

  return (
    <section id="corporate" ref={root} aria-labelledby="corporate-title" className="bg-panel py-20 md:py-32">
      <div className="wrap">
        <div className="grid gap-12 lg:grid-cols-12 lg:gap-16">
          <div className="lg:col-span-7">
            <SectionHead
              id="corporate"
              title={corporate.heading.map((l, i) => (
                <span key={l} className={`block ${i === last ? "text-papaya" : ""}`}>
                  {l}
                </span>
              ))}
              meta={`For company teams. Confirmed for ${corporate.month} ${corporate.year}.`}
            />
            <p data-reveal className="mt-8 max-w-xl text-lg leading-relaxed md:text-xl">
              {corporate.pitch}
            </p>
            <div data-reveal className="mt-8 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
              <a href={COMPANY_FORM_URL} className="btn btn-primary">
                <ClipboardList size={18} aria-hidden />
                Register your interest
              </a>
              {brand.whatsappCorporateUrl && (
                <a href={brand.whatsappCorporateUrl} target="_blank" rel="noopener noreferrer" className="btn btn-ghost">
                  <MessageCircle size={18} aria-hidden />
                  WhatsApp us
                </a>
              )}
              {brand.email && (
                <a
                  href={`mailto:${brand.email}?subject=${encodeURIComponent(`${corporate.heading.join(" ")}, ${corporate.month} ${corporate.year}`)}`}
                  className="btn btn-ghost"
                >
                  <Mail size={18} aria-hidden />
                  Email us
                </a>
              )}
            </div>
            <p data-reveal className="mt-5 max-w-xl text-[0.9375rem] text-muted">
              {corporate.note}
            </p>
          </div>

          {/* The date, as big as it goes, with what is fixed so far */}
          <div data-reveal className="@container flex flex-col justify-between gap-10 rounded-sm bg-papaya p-6 text-papaya-ink md:p-8 lg:col-span-5">
            <p className="display">
              <span className="block text-[23cqi] leading-[0.9]">{corporate.month}</span>
              <span className="block text-[23cqi] leading-[0.9]">{corporate.year}</span>
            </p>
            <dl className="border-t border-papaya-ink/25">
              {corporate.facts.map((f) => (
                <div key={f.k} className="flex items-baseline justify-between gap-6 border-b border-papaya-ink/25 py-3 last:border-0 last:pb-0">
                  <dt>{f.k}</dt>
                  <dd className="text-right font-bold">{f.v ?? "To be announced"}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>

        {fixtures.length > 0 && (
          <div className="mt-16 md:mt-20">
            <h3 data-reveal className="text-xl font-bold tracking-tight md:text-2xl">
              Before that, for companies
            </h3>
            <ul className="mt-6 border-t border-line">
              {fixtures.map((f) => (
                <li
                  key={`${f.when}-${f.title}`}
                  data-reveal
                  className="grid gap-1 border-b border-line py-5 md:grid-cols-[11rem_1fr_1fr] md:items-baseline md:gap-8"
                >
                  <span className="font-semibold text-papaya">{f.when}</span>
                  <span className="text-lg font-semibold">{f.title}</span>
                  <span className="text-muted">{f.detail}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </section>
  );
}
