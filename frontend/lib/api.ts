// Talks to the FastAPI backend. Requests go to /api on this site, and Next.js
// forwards them to the backend (see next.config.ts), so phones on the same
// network and the hosted site need no extra setup.

/** Off: the site opens without signing in. Turn on together with the backend's REQUIRE_SIGN_IN. */
export const REQUIRE_SIGN_IN = process.env.NEXT_PUBLIC_REQUIRE_SIGN_IN === "true";

/** Thrown when the session is missing or expired. */
export class SignInRequired extends Error {}

/** Sends the browser to the login page, coming back here afterwards. */
export function goToSignIn() {
  const here = window.location.pathname + window.location.search;
  window.location.href = `/login?next=${encodeURIComponent(here)}`;
}

/** The cohort version on screen, sent with every change so the server can
 *  reply with only what changed and refuse to overwrite edits not seen yet
 *  (backend/app/changes.py). Kept by the store. */
let cohortVersion: number | undefined;

export function setCohortVersion(version: number | undefined) {
  cohortVersion = version;
}

export async function api<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  const hasBody = init.body !== undefined;
  // A file is sent as it is; anything else as JSON.
  const file = init.body instanceof Blob ? init.body : undefined;
  const method = init.method ?? (hasBody ? "POST" : "GET");
  const headers: Record<string, string> = {};
  if (hasBody) headers["Content-Type"] = file ? "application/octet-stream" : "application/json";
  if (method !== "GET" && cohortVersion !== undefined) headers["X-Cohort-Version"] = String(cohortVersion);
  const res = await fetch(`/api${path}`, {
    method,
    headers,
    // undefined means "clear this field", which JSON can only say as null.
    body: file ?? (hasBody ? JSON.stringify(init.body, (_key, value) => (value === undefined ? null : value)) : undefined),
  });
  // With sign-in off there's no login page to go to, so a refusal shows its message instead.
  if (res.status === 401 && REQUIRE_SIGN_IN && !path.startsWith("/auth/")) throw new SignInRequired("Please sign in.");
  if (!res.ok) {
    let message = `Something went wrong (${res.status}).`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      // Not JSON: keep the generic message.
    }
    throw new Error(message);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export async function signOut() {
  try {
    await api("/auth/logout", { method: "POST" });
  } finally {
    window.location.href = "/login";
  }
}
