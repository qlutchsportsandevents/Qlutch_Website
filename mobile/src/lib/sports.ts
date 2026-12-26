/** The sports Qlutch scores. Ids match Django's `core.models.Sport`. */
export const SPORTS = [
  { id: "cricket", name: "Cricket", icon: "cricket" },
  { id: "badminton", name: "Badminton", icon: "badminton" },
  { id: "pickleball", name: "Pickleball", icon: "table-tennis" },
  { id: "volleyball", name: "Volleyball", icon: "volleyball" },
  { id: "football", name: "Football", icon: "soccer" },
] as const;

export const sportOf = (id: string) => SPORTS.find((s) => s.id === id) ?? SPORTS[0];
