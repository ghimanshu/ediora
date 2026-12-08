import { NextRequest, NextResponse } from "next/server";
const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET, POST, OPTIONS", "Access-Control-Allow-Headers": "Authorization, Content-Type", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" };
export function OPTIONS() { return new NextResponse(null, { status: 204, headers: cors }); }
async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const endpoint = path.join("/");
  const allowed = request.method === "GET" ? /^(me|articles|articles\/\d+\/document)$/ : /^(register|login|forgot|resend|reset|logout|articles|articles\/\d+\/review)$/;
  const code = request.nextUrl.searchParams.get("editor_code") ?? "";
  const slug = request.nextUrl.searchParams.get("journal_slug") ?? "";
  if (!allowed.test(endpoint) || !/^[a-z0-9]{8}$/.test(code) || slug.length > 150 || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug)) return NextResponse.json({ detail: "Invalid request" }, { status: 400, headers: cors });
  try {
    const upstream: Record<string, string> = {};
    const authorization = request.headers.get("authorization");
    if (authorization) upstream.Authorization = authorization;
    let body: string | undefined;
    if (request.method === "POST") {
      const key = process.env.INTERNAL_API_KEY;
      if (!key) return NextResponse.json({ detail: "Internal API gateway is not configured" }, { status: 503, headers: cors });
      upstream["X-Internal-API-Key"] = key;
      upstream["Content-Type"] = "application/json";
      const reader = request.body?.getReader(); const chunks: Uint8Array[] = []; let size = 0;
      if (reader) while (true) { const { value, done } = await reader.read(); if (done) break; size += value.byteLength; if (size > 15000000) { await reader.cancel(); return NextResponse.json({ detail: "Request is too large" }, { status: 413, headers: cors }); } chunks.push(value); }
      body = Buffer.concat(chunks).toString("utf8") || "{}";
    }
    const response = await fetch(`${process.env.BACKEND_URL ?? "http://localhost:8000"}/api/v1/public/journals/${code}/${slug}/account/${endpoint}`, { method: request.method, headers: upstream, body, cache: "no-store", signal: AbortSignal.timeout(30000) });
    const contentType = response.headers.get("content-type") ?? "application/json";
    const headers = { ...cors, "Content-Type": contentType, ...(response.headers.get("content-disposition") ? { "Content-Disposition": response.headers.get("content-disposition")! } : {}) };
    return new NextResponse(response.body, { status: response.status, headers });
  } catch { return NextResponse.json({ detail: "Journal account service is unavailable. Please try again." }, { status: 502, headers: cors }); }
}
export const GET = proxy;
export const POST = proxy;
