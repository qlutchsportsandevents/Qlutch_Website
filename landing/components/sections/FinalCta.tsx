"use client";

import { useRef } from "react";
import { site } from "@/content/site";
import { REGISTER_URL } from "@/lib/app";
import { gsap, MQ, useGSAP } from "@/lib/gsap";
import { useReveal } from "@/components/ui/useReveal";
import MagneticButton from "@/components/ui/MagneticButton";
import { InstagramIcon } from "@/components/ui/Icons";

/** The ending: huge type that slides together as it arrives, magnetic buttons. */
export default function FinalCta() {
  const root = useRef<HTMLElement>(null);
  useReveal(root, "top 70%");

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(MQ.motion, () => {
        gsap.utils.toArray<HTMLElement>(".cta-line").forEach((line, i) => {
          gsap.fromTo(
            line,
            { xPercent: i % 2 ? 12 : -12 },
            {
              xPercent: 0,
              ease: "none",
              scrollTrigger: { trigger: root.current, start: "top bottom", end: "top 25%", scrub: 0.6 },
            },
          );
        });
      });
    },
    { scope: root },
  );

  const { cta, brand } = site;
  return (
    <section id="register" ref={root} aria-labelledby="cta-title" className="overflow-hidden py-28 md:py-44">
      <div className="wrap">
        <h2 id="cta-title" className="display text-[clamp(3.5rem,11.5vw,11rem)]">
          {cta.headline.map((l, i) => (
            <span key={l} className={`cta-line block ${i === 1 ? "text-papaya md:text-right" : ""}`}>
              {l}
            </span>
          ))}
        </h2>
        <div className="mt-12 flex flex-col gap-8 md:mt-16 md:flex-row md:items-end md:justify-between">
          <div data-reveal className="max-w-md">
            <p className="text-lg text-muted md:text-xl">{cta.text}</p>
            {brand.phone && (
              <p className="mt-4 text-muted">
                Or call / WhatsApp{" "}
                <a href={brand.whatsappRegisterUrl ?? `tel:${brand.phone.replace(/[^\d+]/g, "")}`} target="_blank" rel="noopener noreferrer" className="link-sweep font-semibold text-steel">
                  {brand.phone}
                </a>
              </p>
            )}
          </div>
          <div data-reveal className="flex flex-col gap-3 sm:flex-row">
            <MagneticButton href={REGISTER_URL} external={false}>Register a team</MagneticButton>
            <MagneticButton href={brand.instagramUrl} variant="ghost" icon={<InstagramIcon size={18} />}>
              Follow @{brand.instagram}
            </MagneticButton>
          </div>
        </div>
      </div>
    </section>
  );
}
