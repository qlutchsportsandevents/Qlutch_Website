// Which reminders there should be. No phone features here, so it can be tested.

import { moment } from './dates.ts';

type Upcoming = {
  id: number;
  status: string;
  scheduled_at: string | null;
  tournament: string | null;
  a: { name: string };
  b: { name: string };
};
export type Reminder = { id: string; at: number; title: string; body: string };

// To save battery Android may show a reminder up to about an hour late, and being exact needs a
// permission meant for alarm clocks. So ask for it early enough to be useful even then.
const BEFORE_MS = 90 * 60 * 1000;

/** One for each match still to come, if there's still time for it. */
export function reminders(matches: Upcoming[], now: number): Reminder[] {
  return matches.flatMap((m) => {
    if (m.status !== 'scheduled' || !m.scheduled_at) return [];
    const at = new Date(m.scheduled_at).getTime() - BEFORE_MS;
    if (!(at > now)) return [];
    const where = m.tournament ? `${m.tournament}: ` : '';
    return [
      {
        id: `match-${m.id}`,
        at,
        title: `You’re scoring ${m.a.name} v ${m.b.name}`,
        body: `${where}${moment(m.scheduled_at)}`,
      },
    ];
  });
}

/** What to change on the phone: a match moved, called off, or given to someone else. */
export function changes(set: Reminder[], wanted: Reminder[]): { cancel: string[]; add: Reminder[] } {
  const same = (x: Reminder, y: Reminder) =>
    x.id === y.id && x.at === y.at && x.title === y.title && x.body === y.body;
  return {
    cancel: set.filter((s) => !wanted.some((w) => same(s, w))).map((s) => s.id),
    add: wanted.filter((w) => !set.some((s) => same(s, w))),
  };
}
