"use client";

import { useEffect, useState } from "react";
import { ArrowUpRight, MessageCircle } from "lucide-react";
import { site } from "@/content/site";

/**
 * Phones only (under 640px, where the nav hides its Register button).
 * Appears once the hero has scrolled away and hides again over the final CTA
 * and footer, which carry the same actions, so it never doubles up.
 */
export default function MobileBar() {
  const [show, setShow] = useState(false);
  const { brand } = site;

  useEffect(() => {
    const seen = new Map<Element, boolean>();
    const targets = ["top", "register"]
      .map((id) => document.getElementById(id))
      .concat(document.querySelector("footer"))
      .filter((el): el is HTMLElement => !!el);
    const io = new IntersectionObserver((entries) => {
      for (const e of entries) seen.set(e.target, e.isIntersecting);
      setShow(![...seen.values()].some(Boolean));
    });
    targets.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);

  return (
    <div
      aria-hidden={!show}
      inert={!show}
      className={`fixed inset-x-0 bottom-0 z-40 border-t border-line bg-ground/90 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] backdrop-blur-md transition-transform duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] sm:hidden ${
        show ? "translate-y-0" : "translate-y-full"
      }`}
    >
      <div className="flex gap-2">
        <a href={brand.registerUrl} target="_blank" rel="noopener noreferrer" className="btn btn-primary min-h-12 flex-1 px-4 text-[0.9375rem]">
          Register team
          <ArrowUpRight size={18} className="btn-icon" aria-hidden />
        </a>
        {brand.whatsappRegisterUrl && (
          <a href={brand.whatsappRegisterUrl} target="_blank" rel="noopener noreferrer" className="btn btn-ghost min-h-12 px-4 text-[0.9375rem]">
            <MessageCircle size={18} aria-hidden />
            WhatsApp
          </a>
        )}
      </div>
    </div>
  );
}
