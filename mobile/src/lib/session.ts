/** Who is signed in. Scoring works without it; sharing a match live needs it. */
import * as Crypto from "expo-crypto";
import * as WebBrowser from "expo-web-browser";

import { API_URL, ApiError, request } from "./api";
import { secure } from "./secure";
import { Store, useStore } from "./store";

type User = { email: string; name: string; player: string };
type Session = { access: string; refresh: string; user: User };

function load(): Session | null {
  try {
    const saved = secure.get();
    return saved ? (JSON.parse(saved) as Session) : null;
  } catch {
    return null; // unreadable, for example after restoring a phone: sign in again
  }
}

const session = new Store<Session | null>(load());

function save(next: Session | null): void {
  if (next) secure.set(JSON.stringify(next));
  else void secure.remove();
  session.set(next);
}

export const useUser = (): User | null => useStore(session)?.user ?? null;
export const signedIn = (): boolean => session.get() !== null;
export const onSessionChange = session.subscribe;

const urlSafe = (base64: string) =>
  base64.replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
const secret = () => urlSafe(btoa(String.fromCharCode(...Crypto.getRandomBytes(32))));

/** Sign in on the website, in the browser. False if they changed their mind.
 *
 * The browser comes back with a code that only works together with `verifier`, which never
 * leaves the app until then (see accounts/app_sign_in.py). */
export async function signIn(): Promise<boolean> {
  const verifier = secret();
  const state = secret();
  const digest = await Crypto.digestStringAsync(Crypto.CryptoDigestAlgorithm.SHA256, verifier, {
    encoding: Crypto.CryptoEncoding.BASE64,
  });
  const page = `${API_URL}/app/sign-in/?challenge=${urlSafe(digest)}&state=${state}`;
  const result = await WebBrowser.openAuthSessionAsync(page, "qlutch://auth");
  if (result.type !== "success") return false;
  const query = new URL(result.url).searchParams;
  const code = query.get("code");
  if (!code || query.get("state") !== state) throw new Error("That sign-in didn’t finish.");
  save(await request<Session>("/auth/app/", { method: "POST", body: { code, verifier } }));
  return true;
}

export const signOut = (): void => save(null);

export async function deleteAccount(): Promise<void> {
  await authed("/me/", { method: "DELETE" });
  save(null);
}

let refreshing: Promise<void> | null = null;

async function refresh(): Promise<void> {
  const old = session.get();
  if (!old) return;
  try {
    const tokens = await request<{ access: string; refresh: string }>("/auth/refresh/", {
      method: "POST",
      body: { refresh: old.refresh },
    });
    if (session.get() === old) save({ ...old, ...tokens });
  } catch (error) {
    // Too long away, or the account is gone. Matches on the phone aren't touched.
    if (error instanceof ApiError && error.status === 401 && session.get() === old) save(null);
    throw error;
  }
}

/** `request` as the signed-in user, renewing the sign-in when it has run out. */
export async function authed<T>(
  path: string,
  options: { method?: "GET" | "POST" | "DELETE"; body?: unknown } = {},
): Promise<T> {
  const send = () => request<T>(path, { ...options, token: session.get()?.access });
  if (!session.get()) throw new ApiError(401, "Sign in first.");
  try {
    return await send();
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) throw error;
    refreshing ??= refresh().finally(() => {
      refreshing = null;
    });
    await refreshing;
    return send();
  }
}
