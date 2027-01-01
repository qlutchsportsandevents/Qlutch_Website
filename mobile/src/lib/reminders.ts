/** Reminders before the matches you've been asked to score. Off until someone turns them on.
 *
 * The phone sets them itself from the list the server last sent, so they work without a signal.
 * A match that's moved is put right the next time My matches is opened. */
import { router } from "expo-router";

import { kv } from "./kv";
import type { ServerMatch } from "./matches";
import { allowed, cancel, listen, schedule, scheduled } from "./notify";
import { changes, reminders, type Reminder } from "./reminderPlan";
import { onSessionChange, signedIn } from "./session";
import { Store, useStore } from "./store";

const KEY = "reminders";
const on = new Store(kv.get(KEY) === "on");
export const useReminders = (): boolean => useStore(on);

let last: Promise<void> = Promise.resolve();

/** One at a time, or two lists could each set the same reminder. */
function set(wanted: Reminder[]): Promise<void> {
  last = last
    .then(async () => {
      const { cancel: gone, add } = changes(await scheduled(), wanted);
      for (const id of gone) await cancel(id);
      for (const reminder of add) await schedule(reminder);
    })
    .catch((error) => console.warn("Couldn’t set the reminders", error));
  return last;
}

/** The latest list of matches to score. */
export async function remindOf(matches: ServerMatch[]): Promise<void> {
  if (on.get()) await set(reminders(matches, Date.now()));
}

/** False if the phone doesn't let Qlutch show notifications. */
export async function setReminders(next: boolean, matches: ServerMatch[]): Promise<boolean> {
  if (next && !(await allowed())) return false;
  kv.set(KEY, next ? "on" : "off");
  on.set(next);
  await set(next ? reminders(matches, Date.now()) : []);
  return true;
}

/** Called once, when the app starts. */
export function startReminders(): () => void {
  const taps = listen(() => router.navigate("/matches"));
  const session = onSessionChange(() => {
    if (!signedIn()) void set([]); // the next person's matches aren't these
  });
  return () => {
    taps();
    session();
  };
}
