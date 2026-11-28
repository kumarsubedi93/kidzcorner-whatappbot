// Per-IP rate limit for the API proxy (second layer behind nginx's limit_req).
// Fixed one-minute window, kept in memory per instance.
import { NextRequest, NextResponse } from "next/server";

const LIMIT = Number(process.env.RATE_LIMIT_PER_MINUTE ?? 120);
const WINDOW_MS = 60_000;
const hits = new Map<string, { count: number; reset: number }>();

export function middleware(req: NextRequest) {
  const ip = req.headers.get("x-real-ip") ?? req.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ?? "unknown";
  const now = Date.now();
  let entry = hits.get(ip);
  if (!entry || entry.reset <= now) {
    entry = { count: 0, reset: now + WINDOW_MS };
    hits.set(ip, entry);
    if (hits.size > 10_000) for (const [k, v] of hits) if (v.reset <= now) hits.delete(k);
  }
  entry.count += 1;
  const remaining = Math.max(0, LIMIT - entry.count);
  if (entry.count > LIMIT) {
    return NextResponse.json(
      { error: "Too many requests. Please wait a moment." },
      { status: 429, headers: { "Retry-After": String(Math.ceil((entry.reset - now) / 1000)) } },
    );
  }
  const res = NextResponse.next();
  res.headers.set("X-RateLimit-Limit", String(LIMIT));
  res.headers.set("X-RateLimit-Remaining", String(remaining));
  return res;
}

export const config = { matcher: "/api/:path*" };
