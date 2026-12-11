import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";

const headers = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
  "Access-Control-Allow-Headers": "Accept",
  "Cache-Control": "no-store",
  "X-Content-Type-Options": "nosniff",
};

export function OPTIONS() {
  return new NextResponse(null, { status: 204, headers });
}

export async function GET(request: NextRequest) {
  const ids = ["editor_id", "journal_id", "page_id"].map((key) => request.nextUrl.searchParams.get(key) ?? "");
  if (ids.some((id) => !/^[1-9]\d*$/.test(id) || !Number.isSafeInteger(Number(id)))) {
    return NextResponse.json({ detail: "Valid editor, journal and page IDs are required" }, { status: 422, headers });
  }
  try {
    const backend = process.env.BACKEND_URL ?? "http://localhost:8000";
    const response = await fetch(`${backend}/api/v1/public/journals/by-id/${ids[0]}/${ids[1]}/pages/${ids[2]}`, {
      headers: { Accept: "application/json" }, cache: "no-store", signal: AbortSignal.timeout(20000),
    });
    return NextResponse.json(await response.json(), { status: response.status, headers });
  } catch {
    return NextResponse.json({ detail: "Page content is temporarily unavailable" }, { status: 502, headers });
  }
}
