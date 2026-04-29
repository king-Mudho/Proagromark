/**
 * app/api/health/route.ts
 * Health check endpoint for Docker, load balancers, and uptime monitoring.
 */

import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";
export const revalidate = 0;

export async function GET() {
  const startTime = performance.now();

  const checks: Record<string, { status: string; latency_ms?: number }> = {};

  // Check backend API reachability
  const apiUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://api:8000";
  try {
    const start  = performance.now();
    const resp   = await fetch(`${apiUrl}/api/health/`, {
      signal: AbortSignal.timeout(5000),
    });
    const latency = Math.round(performance.now() - start);
    checks.backend = {
      status:     resp.ok ? "ok" : "degraded",
      latency_ms: latency,
    };
  } catch {
    checks.backend = { status: "unreachable" };
  }

  const allOk      = Object.values(checks).every((c) => c.status === "ok");
  const duration   = Math.round(performance.now() - startTime);

  return NextResponse.json(
    {
      status:      allOk ? "healthy" : "degraded",
      checks,
      duration_ms: duration,
      timestamp:   new Date().toISOString(),
    },
    { status: allOk ? 200 : 503 }
  );
}
