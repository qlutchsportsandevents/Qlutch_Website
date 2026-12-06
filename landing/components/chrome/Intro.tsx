"use client";

import { useEffect } from "react";
import Image from "next/image";

/**
 * Branded intro: wordmark scales in, a line draws, then the panel wipes up (~1.4 s).
 * Entirely CSS (see globals.css) so it starts before JavaScript. This component only
 * makes it skippable: any click, key or scroll ends it at once.
 */
export default function Intro() {
  useEffect(() => {
    const html = document.documentElement;
    if (!html.classList.contains("intro")) return;
    const events = ["pointerdown", "keydown", "wheel", "touchstart"] as const;
    const cleanup = () => events.forEach((e) => window.removeEventListener(e, skip));
    let doneTimer = 0;
    const finish = () => {
      html.classList.add("intro-done");
      cleanup();
    };
    function skip() {
      html.classList.add("intro-skip");
      cleanup();
      window.clearTimeout(doneTimer);
      doneTimer = window.setTimeout(finish, 320);
    }
    events.forEach((e) => window.addEventListener(e, skip, { passive: true }));
    // The CSS wipe ends at ~1.42s; remove the overlay just after.
    doneTimer = window.setTimeout(finish, 1500);
    return () => {
      window.clearTimeout(doneTimer);
      cleanup();
    };
  }, []);

  return (
    <div className="intro-overlay" aria-hidden="true">
      <div className="intro-mark flex flex-col items-center gap-5">
        <Image src="/brand/qlutch-mark-alpha.png" alt="" width={355} height={132} priority className="h-20 w-auto" />
        <span className="display text-6xl tracking-[0.06em] md:text-8xl">Qlutch</span>
        <span className="intro-line block h-[2px] w-40 origin-left bg-papaya" />
      </div>
    </div>
  );
}
