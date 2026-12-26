/**
 * Where the Django app lives (live scores, sign-in, the captain's page).
 *
 * On Vercel the landing page and Django share one domain, so links are same-origin ("").
 * In development Django runs on its own port; NEXT_PUBLIC_API_BASE overrides either.
 */
export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ??
  (process.env.NODE_ENV === "development" ? "http://localhost:8010" : "");

export const appUrl = (path: string) => `${API_BASE}${path}`;

/** The captain's way in: sign in, name your team, spin. */
export const REGISTER_URL = appUrl("/captain/");
/** The form a company fills in about the corporate tournament (Django: corporate/). */
export const COMPANY_FORM_URL = appUrl("/corporate/");
/** Your own page; it asks you to sign in first if you haven't. */
export const SIGN_IN_URL = appUrl("/me/");
