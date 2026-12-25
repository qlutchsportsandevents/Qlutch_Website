"use client";

import { useEffect, useLayoutEffect, useRef, useSyncExternalStore } from "react";
import { CalendarDays, House, Info, Trophy, Users } from "lucide-react";
import { ScrollTrigger } from "@/lib/gsap";
import { useLiveMatches } from "@/lib/live";
import { getLenis } from "@/lib/scroll";
import { PHONE, ROUTES, TABS } from "./tabs";

const ICONS = { home: House, events: CalendarDays, results: Trophy, about: Info, team: Users };

/* The open tab is the address (#goal), so links can be shared and the back button works. */
const listeners = new Set<() => void>();
const subscribe = (cb: () => void) => {
  listeners.add(cb);
  window.addEventListener("popstate", cb);
  return () => {
    listeners.delete(cb);
    window.removeEventListener("popstate", cb);
  };
};
const readHash = () => (ROUTES[location.hash] ? location.hash : "#top");

function scrollToTop(hash: string) {
  // Most tabs start at the top; "#register" sits lower down on Home.
  const y = hash === "#register" ? (document.getElementById("register")?.getBoundingClientRect().top ?? 0) + scrollY - 64 : 0;
  const lenis = getLenis();
  if (lenis) lenis.scrollTo(y, { immediate: true, force: true });
  else window.scrollTo({ top: y, behavior: "instant" });
}

/**
 * Phones only (under 640px): the tab bar at the bottom and, for tabs with more than one page,
 * a row of sub-tabs under the header. Which sections each tab shows is CSS, keyed on
 * <html data-tab data-sub>, so every section stays mounted and its video and motion keep working.
 */
export default function MobileBar() {
  const hash = useSyncExternalStore(subscribe, readHash, () => "#top");
  const [tabId, subId] = ROUTES[hash];
  const tab = TABS.find((t) => t.id === tabId) ?? TABS[0];
  const live = useLiveMatches().length > 0;
  const first = useRef(true);

  useLayoutEffect(() => {
    const html = document.documentElement;
    html.dataset.tab = tabId;
    html.dataset.sub = subId;
    if (!window.matchMedia(PHONE).matches) return;
    if (!first.current) html.dataset.toured = ""; // the hero has had its entrance
    if (!first.current || hash === "#register") scrollToTop(hash);
    first.current = false;
    // Hidden sections have no size. Measure again, or their entrances never play.
    ScrollTrigger.refresh();
  }, [hash, tabId, subId]);

  // Any "#section" link on the page (tabs, hero button, logo, footer) opens its tab on phones.
  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      const link = (e.target as Element).closest?.<HTMLAnchorElement>('a[href^="#"]');
      const next = link?.getAttribute("href");
      if (!link || !next || !ROUTES[next] || e.metaKey || e.ctrlKey || e.shiftKey) return;
      if (!window.matchMedia(PHONE).matches) return;
      e.preventDefault();
      e.stopPropagation();
      if (location.hash === next) return scrollToTop(next);
      history.pushState(history.state, "", next);
      listeners.forEach((l) => l());
      // From a link inside the page, take keyboard and screen-reader users along.
      if (!link.closest("[data-tabs]")) {
        const section = document.querySelector<HTMLElement>(next);
        section?.setAttribute("tabindex", "-1");
        section?.focus({ preventScroll: true });
      }
    };
    window.addEventListener("click", onClick, true);
    return () => window.removeEventListener("click", onClick, true);
  }, []);

  return (
    <>
      {tab.subs && (
        <nav
          data-tabs
          aria-label={tab.label}
          className="fixed inset-x-0 top-16 z-40 flex border-b border-line bg-ground px-3 sm:hidden"
        >
          {tab.subs.map((s) => (
            <a
              key={s.id}
              href={s.href}
              aria-current={s.id === subId ? "page" : undefined}
              className="flex h-12 flex-1 items-center justify-center gap-2 border-b-2 border-transparent text-sm font-semibold whitespace-nowrap text-muted aria-[current]:border-papaya aria-[current]:text-steel"
            >
              {s.id === "live" && live && <span className="pulse-dot" aria-hidden="true" />}
              {s.label}
            </a>
          ))}
        </nav>
      )}
      <nav
        data-tabs
        aria-label="Tabs"
        className="fixed inset-x-0 bottom-0 z-40 flex border-t border-line bg-panel px-1 pb-[env(safe-area-inset-bottom)] sm:hidden"
      >
        {TABS.map((t) => {
          const Icon = ICONS[t.id];
          return (
            <a
              key={t.id}
              href={t.href}
              aria-current={t.id === tabId ? "page" : undefined}
              className="relative flex h-16 flex-1 flex-col items-center justify-center gap-1 text-xs font-semibold text-muted aria-[current]:text-papaya"
            >
              <Icon size={22} strokeWidth={1.8} aria-hidden />
              {t.label}
              {t.id === "results" && live && <span className="pulse-dot absolute top-2.5 left-[calc(50%+14px)]" aria-hidden="true" />}
            </a>
          );
        })}
      </nav>
    </>
  );
}
