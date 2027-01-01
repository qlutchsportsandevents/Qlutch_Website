/** The usual ways each sport is played, to start a match in a tap or two. */
import type { SportId } from "@/engine/sport";

type Preset = { label: string; rules: Record<string, unknown> };

export const PRESETS: Record<SportId, Preset[]> = {
  badminton: [
    { label: "Best of 3 to 21", rules: { best_of: 3, points: 21, cap: 30 } },
    { label: "One game to 21", rules: { best_of: 1, points: 21, cap: 30 } },
    { label: "Best of 3 to 15", rules: { best_of: 3, points: 15, cap: 21 } },
    { label: "One game to 15", rules: { best_of: 1, points: 15, cap: 21 } },
    { label: "Best of 3 to 11", rules: { best_of: 3, points: 11, cap: 15 } },
  ],
  pickleball: [
    { label: "Best of 3 to 11", rules: { best_of: 3, points: 11 } },
    { label: "One game to 11", rules: { best_of: 1, points: 11 } },
    { label: "One game to 15", rules: { best_of: 1, points: 15 } },
    { label: "One game to 21", rules: { best_of: 1, points: 21 } },
  ],
  volleyball: [
    { label: "Best of 3 to 25", rules: { best_of: 3, points: 25, last_points: 15 } },
    { label: "Best of 5 to 25", rules: { best_of: 5, points: 25, last_points: 15 } },
    { label: "Best of 3 to 15", rules: { best_of: 3, points: 15, last_points: null } },
    { label: "One set to 25", rules: { best_of: 1, points: 25, last_points: null } },
  ],
  football: [
    { label: "2 × 45 min", rules: { periods: 2, minutes: 45 } },
    { label: "2 × 30 min", rules: { periods: 2, minutes: 30 } },
    { label: "2 × 20 min", rules: { periods: 2, minutes: 20 } },
    { label: "2 × 15 min", rules: { periods: 2, minutes: 15 } },
    { label: "2 × 10 min", rules: { periods: 2, minutes: 10 } },
    { label: "4 × 10 min", rules: { periods: 4, minutes: 10 } },
  ],
};
