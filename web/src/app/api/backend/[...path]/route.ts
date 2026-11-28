// Server-side proxy to the Flask backend. Credentials never reach the browser.
// Production: every request is signed with HMAC-SHA256 (key id + secret key), the same scheme
// the backend uses for KidzCorner (see backend/app/security.py). Dev fallback: bearer token.
import { createHash, createHmac, randomBytes } from "node:crypto";
import { NextRequest } from "next/server";

export const runtime = "nodejs";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:5001";
const KEY_ID = process.env.BACKEND_KEY_ID ?? "";
const SECRET = process.env.BACKEND_SECRET_KEY ?? "";
const TOKEN = process.env.BACKEND_ADMIN_TOKEN ?? "";

function sign(method: string, pathWithQuery: string, body: Buffer): Record<string, string> {
  const ts = Math.floor(Date.now() / 1000).toString();
  const nonce = randomBytes(16).toString("hex");
  const bodyHash = createHash("sha256").update(body).digest("hex");
  const msg = [ts, nonce, method.toUpperCase(), pathWithQuery, bodyHash].join("\n");
  const sig = createHmac("sha256", SECRET).update(msg).digest("hex");
  return { "X-KC-Key-Id": KEY_ID, "X-KC-Timestamp": ts, "X-KC-Nonce": nonce, "X-KC-Signature": `sha256=${sig}` };
}

async function proxy(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  const search = req.nextUrl.search;
  const url = `${BACKEND_URL}/api/admin/${path.map(encodeURIComponent).join("/")}${search}`;
  const body = ["GET", "HEAD"].includes(req.method) ? Buffer.alloc(0) : Buffer.from(await req.arrayBuffer());

  // Flask verifies against the decoded path plus the raw query string.
  const signedPath = `/api/admin/${path.join("/")}${search}`;
  const headers: Record<string, string> = SECRET && KEY_ID ? sign(req.method, signedPath, body) : { Authorization: `Bearer ${TOKEN}` };
  const ct = req.headers.get("content-type");
  if (ct) headers["Content-Type"] = ct;
  const acting = req.headers.get("x-acting-staff");
  if (acting) headers["X-Acting-Staff"] = acting;
  const ip = req.headers.get("x-real-ip");
  if (ip) headers["X-Forwarded-For"] = ip;

  const init: RequestInit = { method: req.method, headers, cache: "no-store" };
  if (body.byteLength) init.body = body;

  try {
    const res = await fetch(url, init);
    const out = await res.arrayBuffer();
    const resHeaders: Record<string, string> = { "Content-Type": res.headers.get("content-type") ?? "application/json" };
    const retry = res.headers.get("retry-after");
    if (retry) resHeaders["Retry-After"] = retry;
    return new Response(out.byteLength ? out : null, { status: res.status, headers: resHeaders });
  } catch {
    return Response.json({ error: "Cannot reach the assistant backend. Please try again shortly." }, { status: 502 });
  }
}

export { proxy as GET, proxy as POST, proxy as PUT, proxy as PATCH, proxy as DELETE };
