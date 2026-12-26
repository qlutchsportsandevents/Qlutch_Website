/** Dates in words. */
const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const DAYS = "Sun Mon Tue Wed Thu Fri Sat".split(" ");

/** "2027-02-14" -> "14 Feb". A date, not a moment, so the phone's time zone can't move it. */
export function day(date: string | null): string {
  const [, month, dayOfMonth] = (date ?? "").split("-").map(Number);
  return month ? `${dayOfMonth} ${MONTHS[month - 1]}` : "";
}

/** "Sun 14 Feb, 6:30 PM" on this phone's clock. */
export function moment(when: string | null): string {
  if (!when) return "";
  const t = new Date(when);
  const hour = t.getHours() % 12 || 12;
  const minute = String(t.getMinutes()).padStart(2, "0");
  const half = t.getHours() < 12 ? "AM" : "PM";
  return `${DAYS[t.getDay()]} ${t.getDate()} ${MONTHS[t.getMonth()]}, ${hour}:${minute} ${half}`;
}
