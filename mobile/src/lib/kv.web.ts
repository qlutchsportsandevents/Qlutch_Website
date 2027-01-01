/** The same as kv.ts for the web preview, where SQLite isn't available. */
export const kv = {
  get: (key: string): string | null => localStorage.getItem(key),
  set: (key: string, value: string): void => localStorage.setItem(key, value),
  remove: (key: string): void => localStorage.removeItem(key),
  keys: (): string[] => Object.keys(localStorage),
};
