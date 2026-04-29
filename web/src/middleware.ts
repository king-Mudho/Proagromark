/**
 * middleware.ts
 * Next.js Edge middleware — runs before every request.
 *
 * Responsibilities:
 *   1. Pass through static assets and API routes immediately
 *   2. Redirect logged-in users away from auth pages
 *   3. Redirect unauthenticated users to /auth/login (with ?next=)
 *   4. Enforce role-based access (redirect wrong-role users to their home)
 *
 * Auth strategy: reads `pam_refresh` cookie set by the API client
 * on successful login. Role is read from `pam_role` cookie (set alongside).
 * Both cookies are httpOnly in production; edge middleware cannot read
 * localStorage, so we rely exclusively on cookies here.
 */

import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// ─── Route classifications ────────────────────────────────────────────────────

/** Routes that do not require authentication */
const PUBLIC_PATHS = [
  "/auth/login",
  "/auth/register",
  "/auth/forgot-password",
  "/auth/reset-password",
  "/auth/verify-phone",
  "/auth/otp",
];

/** Routes that require auth but are role-agnostic */
const SHARED_AUTH_PATHS = [
  "/notifications",
  "/advisory",
  "/profile",
];

/** Routes restricted to specific roles only */
const ROLE_ONLY_PATHS: Record<string, string[]> = {
  FARMER:   ["/dashboard"],
  CUSTOMER: ["/shop", "/cart", "/orders", "/payment"],
  DRIVER:   ["/deliveries", "/map", "/earnings"],
  ADMIN:    ["/admin"],
};

/** Where each role lands after login */
const ROLE_HOME: Record<string, string> = {
  FARMER:   "/dashboard",
  CUSTOMER: "/shop",
  DRIVER:   "/deliveries",
  ADMIN:    "/admin/dashboard",
};

// ─── Helper: decode role from cookie ─────────────────────────────────────────

function getRoleFromCookie(request: NextRequest): string | null {
  return request.cookies.get("pam_role")?.value ?? null;
}

function isAuthenticated(request: NextRequest): boolean {
  return request.cookies.has("pam_refresh");
}

// ─── Middleware ────────────────────────────────────────────────────────────────

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // ── 1. Always pass through static files, Next internals, and API routes ───
  if (
    pathname.startsWith("/_next") ||
    pathname.startsWith("/api/")  ||
    pathname.startsWith("/static/") ||
    pathname === "/favicon.ico"   ||
    pathname.includes(".")        // catch *.png, *.svg, *.woff etc.
  ) {
    return NextResponse.next();
  }

  const authed = isAuthenticated(request);
  const role   = getRoleFromCookie(request);

  // ── 2. Block authenticated users from re-entering auth pages ──────────────
  if (PUBLIC_PATHS.some((p) => pathname.startsWith(p))) {
    if (authed && role) {
      const home = ROLE_HOME[role] ?? "/";
      return NextResponse.redirect(new URL(home, request.url));
    }
    return NextResponse.next();
  }

  // ── 3. Redirect unauthenticated users to login ────────────────────────────
  if (!authed) {
    const loginUrl = new URL("/auth/login", request.url);
    // Preserve the intended destination so login can redirect back
    loginUrl.searchParams.set("next", pathname);
    return NextResponse.redirect(loginUrl);
  }

  // ── 4. Role-based access enforcement ─────────────────────────────────────
  if (role) {
    for (const [allowedRole, paths] of Object.entries(ROLE_ONLY_PATHS)) {
      const isRestrictedPath = paths.some((p) => pathname.startsWith(p));
      if (isRestrictedPath && role !== allowedRole) {
        // Role mismatch — redirect to their own home
        const home = ROLE_HOME[role] ?? "/";
        return NextResponse.redirect(new URL(home, request.url));
      }
    }
  }

  // ── 5. Authenticated + correct role — allow ───────────────────────────────
  return NextResponse.next();
}

export const config = {
  /**
   * Run middleware on all routes EXCEPT:
   * - Next.js internals (_next/static, _next/image)
   * - favicon.ico
   * Static assets with extensions are already handled above but
   * excluding them here prevents unnecessary edge invocations.
   */
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico|woff|woff2|ttf|otf)$).*)",
  ],
};
