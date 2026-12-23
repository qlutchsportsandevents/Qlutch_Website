import { site } from "@/content/site";

/** Reviews only appear once there is at least one real one. */
export const HAS_REVIEWS = Object.values(site.reviews).some((list) => list.length > 0);

/**
 * Section anchors, in page order (keep app/page.tsx in the same order).
 * Nav, footer and the section numbers all read this.
 */
export const SECTIONS = [
  { id: "corporate", label: "February" },
  { id: "about", label: "About" },
  { id: "goal", label: "Goal" },
  { id: "why-us", label: "Why us" },
  { id: "past-tournaments", label: "Past tournaments" },
  ...(HAS_REVIEWS ? [{ id: "reviews", label: "Reviews" }] : []),
  { id: "sports", label: "Sports" },
  { id: "founder", label: "Team" },
] as const;

/** "01", "02"… from the section's place in SECTIONS, so numbers never skip. */
export const sectionIndex = (id: string) =>
  String(SECTIONS.findIndex((s) => s.id === id) + 1).padStart(2, "0");
