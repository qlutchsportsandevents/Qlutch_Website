"use client";

import type { RefObject } from "react";
import { gsap, MQ, useGSAP } from "@/lib/gsap";

/**
 * Staggered entrance for every `[data-reveal]` inside `scope` when it scrolls into view.
 * Content is visible without JavaScript and with reduced motion: GSAP only hides it
 * for the instant before it animates in.
 */
export function useReveal(scope: RefObject<HTMLElement | null>, start = "top 78%") {
  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(MQ.motion, () => {
        const items = gsap.utils.toArray<HTMLElement>("[data-reveal]", scope.current);
        if (!items.length) return;
        gsap.from(items, {
          y: 28,
          opacity: 0,
          duration: 0.8,
          ease: "expo.out",
          // ~50ms apart, never more than 0.4s in total
          stagger: { each: Math.min(0.06, 0.4 / items.length) },
          scrollTrigger: { trigger: scope.current, start, once: true },
        });
      });
    },
    { scope },
  );
}
