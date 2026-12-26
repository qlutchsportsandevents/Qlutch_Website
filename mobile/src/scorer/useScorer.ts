import { useState } from "react";

import type { BallEvent } from "@/engine/cricket";
import type { SportEvent } from "@/engine/sport";
import { refusal } from "@/lib/derive";
import { refuse, tick } from "@/lib/haptics";
import { addEvent, undo, type StoredMatch } from "@/lib/matches";

/** Add to a match, but only what its rules allow. */
export function useScorer(match: StoredMatch) {
  const [problem, setProblem] = useState<string | null>(null);

  /** False if it wasn't allowed; `problem` then says why. */
  const add = (event: BallEvent | SportEvent): boolean => {
    const why = refusal(match, event);
    setProblem(why);
    if (why) {
      refuse();
      return false;
    }
    tick();
    addEvent(match.id, event);
    return true;
  };
  const back = () => {
    setProblem(null);
    tick();
    undo(match.id);
  };
  return { add, undo: back, problem, canUndo: match.events.length > 0 || match.close !== null };
}
