/** The web preview has no encrypted storage; it's only used while developing. */
const KEY = "session";

export const secure = {
  get: (): string | null => localStorage.getItem(KEY),
  set: (value: string): void => localStorage.setItem(KEY, value),
  remove: async (): Promise<void> => localStorage.removeItem(KEY),
};
