import { HAS_REVIEWS } from "./sections";
import { appUrl } from "@/lib/app";

/** Phones only: matches Tailwind's `max-sm`. The same number is in the "Phone tabs" block of globals.css. */
export const PHONE = "(max-width: 639.98px)";

export type SubTab = { id: string; label: string; href: string };
export type Tab = { id: "home" | "events" | "about" | "results" | "team"; label: string; href: string; subs?: SubTab[] };

/**
 * The phone layout splits the page into these tabs. Sections stay in app/page.tsx as one page;
 * globals.css ("Phone tabs") shows the ones that belong to the open tab.
 * Adding a section? Give it a tab here and a line there, or phones will never show it.
 */
export const TABS: Tab[] = [
  { id: "home", label: "Home", href: "#top" },
  { id: "events", label: "Events", href: "#corporate" },
  {
    id: "about",
    label: "About",
    href: "#about",
    subs: [
      { id: "about", label: "Qlutch", href: "#about" },
      { id: "goal", label: "Goal", href: "#goal" },
      { id: "why-us", label: "Why us", href: "#why-us" },
      { id: "sports", label: "Sports", href: "#sports" },
    ],
  },
  {
    id: "results",
    label: "Results",
    href: "#past-tournaments",
    subs: [
      { id: "past", label: "Past tournaments", href: "#past-tournaments" },
      ...(HAS_REVIEWS ? [{ id: "reviews", label: "Reviews", href: "#reviews" }] : []),
      { id: "live", label: "Live scores", href: appUrl("/live/") },
    ],
  },
  {
    id: "team",
    label: "Team",
    href: "#founder",
    subs: [
      { id: "founder", label: "Founder", href: "#founder" },
      { id: "team", label: "The team", href: "#team" },
      { id: "contact", label: "Contact", href: "#contact" },
    ],
  },
];

/** "#goal" -> ["about", "goal"]: which tab and sub-tab an address opens. */
export const ROUTES: Record<string, [tab: string, sub: string]> = { "#register": ["home", ""] };
for (const t of TABS) {
  if (!t.subs) ROUTES[t.href] = [t.id, ""];
  else for (const s of t.subs) if (s.href.startsWith("#")) ROUTES[s.href] = [t.id, s.id];
}

/** Runs in <head> before first paint, so a phone never flashes the whole page. */
export const tabScript = `try{var t=${JSON.stringify(ROUTES)}[location.hash]||["home",""],h=document.documentElement;h.dataset.tab=t[0];h.dataset.sub=t[1]}catch(e){}`;
