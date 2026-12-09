import { NextResponse, type NextRequest } from "next/server";

// Headers the backend trusts to say who's asking (backend auth.client_key).
// Whatever a browser sends in them is dropped first.
const PROXY_HEADER = "x-program-ops-proxy";
const CLIENT_HEADER = "x-program-ops-client";

/** The visitor's address as the host sees it: Vercel sets x-real-ip and the
 *  first x-forwarded-for entry itself, overwriting anything a browser sent. */
function visitorAddress(request: NextRequest): string | undefined {
  return (
    request.headers.get("x-real-ip") ??
    request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ??
    undefined
  );
}

/** /api calls go on to the backend (next.config.ts). With PROXY_SECRET set on
 *  both, they carry the visitor's address, so limits on public pages count
 *  each visitor instead of this website as one. */
function forwardApi(request: NextRequest) {
  const headers = new Headers(request.headers);
  headers.delete(PROXY_HEADER);
  headers.delete(CLIENT_HEADER);
  const secret = process.env.PROXY_SECRET;
  const address = visitorAddress(request);
  if (secret && address) {
    headers.set(PROXY_HEADER, secret);
    headers.set(CLIENT_HEADER, address);
  }
  return NextResponse.next({ request: { headers } });
}

// Without a sign-in cookie, admin pages go straight to the login page instead
// of loading first. The backend still checks the session on every request.
// While sign-in is off, the login, sign-up and reset pages send you on to the dashboard.
export function middleware(request: NextRequest) {
  if (request.nextUrl.pathname.startsWith("/api/")) return forwardApi(request);
  const required = process.env.NEXT_PUBLIC_REQUIRE_SIGN_IN === "true";
  if (["/login", "/signup", "/forgot"].includes(request.nextUrl.pathname)) {
    return required ? NextResponse.next() : NextResponse.redirect(new URL("/admin", request.url));
  }
  if (!required || request.cookies.has("session")) return NextResponse.next();
  const url = request.nextUrl.clone();
  url.pathname = "/login";
  url.search = `?next=${encodeURIComponent(request.nextUrl.pathname + request.nextUrl.search)}`;
  return NextResponse.redirect(url);
}

export const config = { matcher: ["/admin/:path*", "/login", "/signup", "/forgot", "/api/:path*"] };
