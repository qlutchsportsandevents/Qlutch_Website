"use client";

import { useEffect, useState } from "react";
import { AnimatePresence, m } from "motion/react";
import { Menu, X, ArrowUpRight } from "lucide-react";
import { lockScroll, scrollToId } from "@/lib/scroll";
import Logo from "@/components/ui/Logo";
import { SECTIONS } from "./sections";
import { appUrl, REGISTER_URL, SIGN_IN_URL } from "@/lib/app";
import { useLiveMatches } from "@/lib/live";

export default function Nav() {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState<string | null>(null);
  const live = useLiveMatches().length > 0;

  // Shrink + blur once the page has moved.
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Highlight the section in view.
  useEffect(() => {
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) if (e.isIntersecting) setActive(e.target.id);
      },
      { rootMargin: "-45% 0px -50% 0px" },
    );
    SECTIONS.forEach((s) => {
      const el = document.getElementById(s.id);
      if (el) io.observe(el);
    });
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    lockScroll(open);
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const go = (e: React.MouseEvent<HTMLAnchorElement>, id: string) => {
    e.preventDefault();
    setOpen(false);
    // Let the menu start closing before we scroll.
    requestAnimationFrame(() => scrollToId(id));
    history.replaceState(null, "", `#${id}`);
  };

  return (
    <header
      className={`fixed inset-x-0 top-0 z-50 transition-[background-color,backdrop-filter,box-shadow] duration-300 ${
        scrolled || open
          ? "bg-ground/75 shadow-[inset_0_-1px_0_rgb(236_237_239/0.08)] backdrop-blur-xl"
          : "bg-transparent"
      }`}
    >
      <a
        href="#main"
        className="sr-only z-[70] rounded-sm bg-papaya px-4 py-3 font-semibold text-papaya-ink focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        Skip to content
      </a>
      <nav
        aria-label="Main"
        className={`wrap flex items-center justify-between transition-[height] duration-300 ${
          scrolled || open ? "h-16" : "h-20 max-sm:h-16"
        }`}
      >
        <a href="#top" onClick={(e) => go(e, "top")} aria-label="Qlutch, back to top" className="shrink-0 max-sm:[&_img]:h-7! max-[359px]:[&_.display]:hidden">
          <Logo size={scrolled || open ? 30 : 36} />
        </a>

        <ul className="hidden items-center gap-5 whitespace-nowrap xl:flex min-[1400px]:gap-7">
          {SECTIONS.map((s) => (
            <li key={s.id}>
              <a
                href={`#${s.id}`}
                onClick={(e) => go(e, s.id)}
                aria-current={active === s.id ? "true" : undefined}
                className={`link-sweep py-2 text-sm font-medium transition-colors ${
                  active === s.id ? "text-steel" : "text-muted hover:text-steel"
                }`}
              >
                {s.label}
              </a>
            </li>
          ))}
          <li>
            <a href={appUrl("/live/")} className="link-sweep flex items-center gap-2 py-2 text-sm font-medium text-muted transition-colors hover:text-steel">
              {live && <span className="pulse-dot" aria-hidden="true" />}
              Live
            </a>
          </li>
        </ul>

        <div className="flex items-center gap-2">
          <a
            href={SIGN_IN_URL}
            className="link-sweep inline-flex min-h-11 items-center px-2 text-sm font-semibold whitespace-nowrap text-steel sm:px-3"
          >
            Sign in
          </a>
          <a
            href={REGISTER_URL}
            className="btn btn-primary min-h-11 px-5 text-sm whitespace-nowrap max-sm:px-4"
          >
            <span>
              Register<span className="max-sm:sr-only"> a team</span>
            </span>
            <ArrowUpRight size={16} className="btn-icon max-sm:hidden" aria-hidden />
          </a>
          <button
            type="button"
            className="grid h-11 w-11 place-items-center rounded-sm text-steel transition-colors hover:bg-panel-2 active:scale-95 max-sm:hidden xl:hidden"
            aria-expanded={open}
            aria-controls="mobile-menu"
            aria-label={open ? "Close menu" : "Open menu"}
            onClick={() => setOpen((o) => !o)}
          >
            {open ? <X size={22} /> : <Menu size={22} />}
          </button>
        </div>
      </nav>

      <AnimatePresence>
        {open && (
          <m.div
            id="mobile-menu"
            key="menu"
            initial={{ clipPath: "inset(0 0 100% 0)" }}
            animate={{ clipPath: "inset(0 0 0% 0)" }}
            exit={{ clipPath: "inset(0 0 100% 0)" }}
            transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
            data-lenis-prevent
            // Height is set outright: the header's backdrop blur makes it, not the screen,
            // the box that "fixed" measures from, so bottom-0 would give zero height.
            className="fixed inset-x-0 top-16 h-[calc(100dvh-4rem)] overflow-y-auto overscroll-contain bg-ground pb-8 xl:hidden"
          >
            <ul className="wrap flex flex-col pt-2">
              {SECTIONS.map((s, i) => (
                <m.li
                  key={s.id}
                  initial={{ opacity: 0, y: 24 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.06 + i * 0.04, duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
                  className="border-b border-line"
                >
                  <a
                    href={`#${s.id}`}
                    onClick={(e) => go(e, s.id)}
                    className="display flex items-center justify-between py-3 text-4xl active:text-papaya"
                  >
                    {s.label}
                    <span className="text-base text-dim">0{i + 1}</span>
                  </a>
                </m.li>
              ))}
              <li className="border-b border-line">
                <a href={appUrl("/live/")} className="display flex items-center justify-between py-3 text-4xl active:text-papaya">
                  Live
                  {live && <span className="pulse-dot" aria-hidden="true" />}
                </a>
              </li>
            </ul>
            <div className="wrap mt-8">
              <a
                href={REGISTER_URL}
                className="btn btn-primary w-full"
              >
                Register a team
                <ArrowUpRight size={18} className="btn-icon" aria-hidden />
              </a>
            </div>
          </m.div>
        )}
      </AnimatePresence>
    </header>
  );
}
