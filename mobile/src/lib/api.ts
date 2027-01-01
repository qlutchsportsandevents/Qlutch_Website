/** Where Django lives. Set EXPO_PUBLIC_API_URL to point a build at another server. */
import { Platform } from "react-native";

import app from "../../app.json";
import { Store } from "./store";

const PRODUCTION = "https://qlutch.vercel.app";
// An Android emulator reaches this Mac at 10.0.2.2, not localhost.
const LOCAL = Platform.OS === "android" ? "http://10.0.2.2:8010" : "http://localhost:8010";

export const API_URL = process.env.EXPO_PUBLIC_API_URL ?? (__DEV__ ? LOCAL : PRODUCTION);

/** Which app this is, for the server to turn away one that is too old (api/middleware.py). */
const VERSION = `${Platform.OS}/${app.expo.android.versionCode}`;

/** The server has said this version is too old. */
export const outdated = new Store(false);

const TIMEOUT_MS = 15_000;

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    /** The server's name for the problem, and anything it sent with it. */
    readonly code: string = "",
    readonly data: Record<string, unknown> = {},
  ) {
    super(message);
  }
}

type Options = { method?: "GET" | "POST" | "DELETE"; body?: unknown; token?: string | null };

/** Throws ApiError if the server said no, or a plain Error if it couldn't be reached. */
export async function request<T>(path: string, options: Options = {}): Promise<T> {
  const { method = "GET", body, token } = options;
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), TIMEOUT_MS);
  try {
    const response = await fetch(`${API_URL}/api/v1${path}`, {
      method,
      headers: {
        Accept: "application/json",
        "X-Qlutch-App": VERSION,
        ...(body !== undefined && { "Content-Type": "application/json" }),
        ...(token && { Authorization: `Bearer ${token}` }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: stop.signal,
      credentials: "omit",
    });
    if (outdated.get() !== (response.status === 426)) outdated.set(response.status === 426);
    if (response.status === 204) return undefined as T;
    if (response.ok) return (await response.json()) as T;
    const data = (await response.json().catch(() => ({}))) as Record<string, unknown>;
    const detail = typeof data.detail === "string" ? data.detail : "Something went wrong.";
    const code = typeof data.code === "string" ? data.code : "";
    throw new ApiError(response.status, detail, code, data);
  } finally {
    clearTimeout(timer);
  }
}
