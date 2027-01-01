/** The same as notify.ts for the web preview, which only remembers what it was asked. */
import type { Reminder } from "./reminderPlan";

const set = new Map<string, Reminder>();

export const allowed = async (): Promise<boolean> => true;
export const scheduled = async (): Promise<Reminder[]> => [...set.values()];
export const schedule = async (r: Reminder): Promise<void> => void set.set(r.id, r);
export const cancel = async (id: string): Promise<void> => void set.delete(id);
export const listen = (_onTap: () => void) => () => {};
