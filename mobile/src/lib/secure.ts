/** The sign-in, kept in the phone's encrypted storage. */
import * as SecureStore from "expo-secure-store";

const KEY = "session";

export const secure = {
  get: (): string | null => SecureStore.getItem(KEY),
  set: (value: string): void => SecureStore.setItem(KEY, value),
  remove: (): Promise<void> => SecureStore.deleteItemAsync(KEY),
};
