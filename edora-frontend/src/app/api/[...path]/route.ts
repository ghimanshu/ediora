import { SESSION_COOKIE, LEGACY_SESSION_COOKIE } from "../../../lib/auth-cookie";
import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";
const backend = process.env.BACKEND_URL ?? "http://localhost:8000";
const origin = process.env.APP_ORIGIN ?? "http://localhost:3000";
const cookieName = SESSION_COOKIE;
const allowed: Record<string, string> = {
  "auth/register": "POST", "auth/register/captcha": "GET", "auth/register-reviewer": "POST", "auth/login": "POST", "auth/logout": "POST",
  "auth/verify-email": "POST", "auth/resend-verification": "POST",
  "auth/me": "GET", "contact": "POST", "templates": "GET",
};
async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const path = (await context.params).path.join("/");
  const versionFile = /^admin\/deployments\/[1-9]\d*\/site\/(?:[a-zA-Z0-9_-]+\/)*[a-zA-Z0-9_.-]+$/.test(path);
  const methods = path === "pdf-templates" ? ["GET"] : path === "admin/pdf-templates" ? ["POST"] : /^admin\/pdf-templates\/[1-9]\d*$/.test(path) ? ["PATCH", "DELETE"] : /^(?:editor|admin)\/articles\/[1-9]\d*\/generate-pdf$/.test(path) ? ["POST"] : path === "admin/editor-approvals" ? ["GET"]
    : /^admin\/editor-approvals\/[1-9]\d*\/decision$/.test(path) ? ["POST"]
    : /^(?:editor|admin)\/email-templates$/.test(path) ? ["GET"]
    : /^(?:editor|admin)\/email-templates\/[a-z][a-z0-9_]*$/.test(path) ? ["PATCH"]
    : (path === "editor/reviewers" || path === "admin/reviewers" || path === "reviewer/articles") ? ["GET"]
    : /^(?:editor|admin)\/articles\/[1-9]\d*\/reviewers$/.test(path) ? ["GET", "POST"]
    : /^(?:editor|admin)\/articles\/[1-9]\d*\/reviewers\/[1-9]\d*\/(?:reassign|email-review)$/.test(path) ? ["POST"]
    : /^reviewer\/articles\/[1-9]\d*\/document$/.test(path) ? ["GET"]
    : /^reviewer\/articles\/[1-9]\d*\/review$/.test(path) ? ["POST"]
    : path === "editor/article-submission-context" ? ["GET"]
    : path === "editor/articles/submit" ? ["POST"]
    : /^(?:editor|admin)\/articles\/[1-9]\d*\/(?:workflow|word|acceptance-letter)$/.test(path) ? ["GET"]
    : /^(?:editor|admin)\/articles\/[1-9]\d*\/(?:manuscript|reviewer-manuscript)$/.test(path) ? ["PATCH"]
    : /^editor\/articles\/[1-9]\d*\/payment-reference$/.test(path) ? ["POST"]
    : /^(?:editor|admin)\/articles\/[1-9]\d*\/(?:accept|reject|payment-review|emails\/retry)$/.test(path) ? ["POST"]
    : /^(?:editor|admin)\/publication-journals$/.test(path) ? ["GET"]
    : /^(?:editor|admin)\/(?:issues|volumes|articles|announcements)(?:\/[1-9]\d*)?$/.test(path) ? (/\/[1-9]\d*$/.test(path) ? ["GET","PATCH","DELETE"] : ["GET","POST"])
    : /^(?:editor|admin)\/(?:volumes|issues)\/[1-9]\d*\/status$/.test(path) ? ["PATCH"]
    : /^admin\/editor-journals\/[1-9]\d*\/(?:status|info|template|logo|pages\/order|pages\/[1-9]\d*\/status)$/.test(path) ? ["PATCH"]
    : /^admin\/editor-journals\/[1-9]\d*\/pages$/.test(path) ? ["POST"]
    : /^admin\/editor-journals\/[1-9]\d*\/pages\/library\/[1-9]\d*$/.test(path) ? ["POST"]
    : /^admin\/editor-journals\/[1-9]\d*\/pages\/[1-9]\d*$/.test(path) ? ["PATCH", "DELETE"]
    : /^admin\/articles\/[1-9]\d*\/status$/.test(path) ? ["PATCH"]
    : /^admin\/articles\/[1-9]\d*\/pdf$/.test(path) ? ["GET"]
    : /^editor\/articles\/[1-9]\d*\/status$/.test(path) ? ["PATCH"]
    : /^admin\/doi-requests\/[1-9]\d*$/.test(path) ? ["GET"]
    : /^admin\/doi-requests\/[1-9]\d*\/activities$/.test(path) ? ["GET"]
    : /^admin\/doi-requests\/[1-9]\d*\/pdf$/.test(path) ? ["GET"]
    : /^editor\/articles\/[1-9]\d*\/new-version$/.test(path) ? ["POST"]
    : /^(?:editor|admin)\/articles\/[1-9]\d*\/doi-request$/.test(path) ? ["GET", "POST"]
    : path === "admin/doi-articles" || path === "admin/doi-requests" ? ["GET"]
    : /^admin\/doi-articles\/[1-9]\d*\/request$/.test(path) ? ["POST"]
    : /^admin\/doi-requests\/[1-9]\d*\/(?:initiate|prepare|publish|check|retry|reconcile|correct)$/.test(path) ? ["POST"]
    : path === "notifications" ? ["GET"]
    : /^notifications\/(?:read-all|[1-9]\d*)$/.test(path) ? ["PATCH"]
    : versionFile ? ["GET"]
    : /^admin\/deployments\/[1-9]\d*\/status$/.test(path) ? ["PATCH"]
    : path === "editor/journal/deployments" ? ["GET", "POST"]
    : /^admin\/editor-journals\/[1-9]\d*\/deployments$/.test(path) ? ["GET"]
    : /^admin\/users(?:\/[1-9]\d*)?$/.test(path)
    ? (path === "admin/users" ? ["GET"] : ["PATCH", "DELETE"])
    : /^admin\/editor-journals\/[1-9]\d*\/export$/.test(path) ? ["GET"]
    : /^editor\/articles\/[1-9]\d*\/pdf$/.test(path) ? ["GET"]
    : /^editor\/(?:articles|volumes)(?:\/[1-9]\d*)?$/.test(path) ? (/^editor\/(articles|volumes)$/.test(path) ? ["GET", "POST"] : ["GET", "PATCH", "DELETE"])
    : path === "admin/journal-editors" || /^admin\/editor-journals(?:\/[1-9]\d*)?$/.test(path) ? ["GET"]
    : /^admin\/templates(?:\/[1-9]\d*)?$/.test(path)
      ? (path === "admin/templates" ? ["GET", "POST"] : ["PATCH", "DELETE"])
      : /^admin\/pages(?:\/[1-9]\d*)?$/.test(path)
        ? (path === "admin/pages" ? ["GET", "POST"] : ["GET", "PATCH", "DELETE"])
      : /^public\/journals\/[a-z0-9]{8}\/[a-z0-9]+(?:-[a-z0-9]+)*$/.test(path) ? ["GET"]
      : path === "editor/profile" ? ["PATCH"]
      : path === "editor/account-settings" ? ["GET", "PATCH"]
      : path === "editor/journal/logo" ? ["PATCH"]
      : /^editor\/pages(?:\/[1-9]\d*)?$/.test(path) ? ["GET"]
      : path === "editor/journals" ? ["GET"]
      : path === "editor/journal" ? ["GET", "POST", "DELETE"]
      : (path === "editor/journal/status" || path === "editor/journal/info") ? ["PATCH"]
      : path === "editor/journal/pages" ? ["POST"]
      : /^editor\/journal\/pages\/library\/[1-9]\d*$/.test(path) ? ["POST"]
      : path === "editor/journal/pages/order" ? ["PATCH"]
      : /^editor\/journal\/pages\/[1-9]\d*\/status$/.test(path) ? ["PATCH"]
      : /^editor\/journal\/pages\/[1-9]\d*$/.test(path) ? ["PATCH", "DELETE"]
      : path === "editor/journal/template" ? ["PATCH"]
      : path === "website/template" ? ["GET", "POST"]
      : allowed[path] ? [allowed[path]] : [];
  if (!methods.length) return NextResponse.json({ detail: "Not found" }, { status: 404 });
  if (!methods.includes(request.method)) return NextResponse.json({ detail: "Method not allowed" }, { status: 405 });
  if (request.method !== "GET" && request.headers.get("origin") !== origin)
    return NextResponse.json({ detail: "Invalid request origin" }, { status: 403 });
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const session = request.cookies.get(cookieName)?.value ?? request.cookies.get(LEGACY_SESSION_COOKIE)?.value;
  if (session) headers.Authorization = `Bearer ${session}`;
  try {
    if (request.method !== "GET") {
      const gatewayKey = process.env.INTERNAL_API_KEY;
      if (!gatewayKey) return NextResponse.json({ detail: "Internal API gateway is not configured" }, { status: 503 });
      headers["X-Internal-API-Key"] = gatewayKey;
      const privateWrite = path.startsWith("reviewer/") || path.startsWith("notifications/") || path.startsWith("editor/") || path.startsWith("admin/") || path === "website/template" || path === "auth/logout";
      if (privateWrite) {
        if (!session) return NextResponse.json({ detail: "Sign in required" }, { status: 401 });
        const identity = await fetch(`${backend}/api/v1/auth/me`, { headers: { Authorization: `Bearer ${session}` }, cache: "no-store", signal: AbortSignal.timeout(20000) });
        if (!identity.ok) return NextResponse.json({ detail: "Session expired or invalid" }, { status: identity.status === 403 ? 403 : 401 });
        const account = await identity.json();
        if (!/^[a-z0-9]{8}$/.test(account.public_code ?? "")) return NextResponse.json({ detail: "Invalid account editor code" }, { status: 502 });
        const requestedCodes = [request.nextUrl.searchParams.get("editor_code"), request.headers.get("x-editor-code")];
        if (requestedCodes.some(code => code !== null && code !== account.public_code)) return NextResponse.json({ detail: "Editor code does not match the authenticated account" }, { status: 403 });
        headers["X-Editor-Code"] = account.public_code;
      }
    }
    const body = request.method === "GET" ? undefined : await request.text();
    const maxBodyBytes = /^admin\/pdf-templates(?:\/[1-9]\d*)?$/.test(path) ? 120000 : (path === "editor/articles/submit" || /^(?:editor|admin)\/articles\/[1-9]\d*\/(?:manuscript|reviewer-manuscript)$/.test(path)) ? 15000000 : (path === "editor/journal/logo" || /^admin\/editor-journals\/[1-9]\d*\/logo$/.test(path)) ? 2800100 : /^(?:editor|admin)\/articles(?:\/[1-9]\d*)?$/.test(path) ? 15000000 : path === "editor/journal" && request.method === "POST" ? 6500000 : /^(?:admin\/pages(?:\/[1-9]\d*)?|editor\/journal\/pages(?:\/[1-9]\d*)?|admin\/editor-journals\/[1-9]\d*\/pages(?:\/[1-9]\d*)?)$/.test(path) ? 650000 : 20000;
    if (body && Buffer.byteLength(body, "utf8") > maxBodyBytes) return NextResponse.json({ detail: "Request too large" }, { status: 413 });
    const upstream = await fetch(`${backend}/api/v1/${path}${request.nextUrl.search}`, {
      method: request.method, headers, body, cache: "no-store", signal: AbortSignal.timeout(20000),
    });
    if (/^reviewer\/articles\/[1-9]\d*\/document$/.test(path) && upstream.ok) {
      const kind=upstream.headers.get("content-type") ?? "";
      if (!["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"].some(type=>kind.startsWith(type))) return NextResponse.json({detail:"Invalid document response"},{status:502});
      return new NextResponse(upstream.body,{status:upstream.status,headers:{"Content-Type":kind,"Content-Disposition":upstream.headers.get("content-disposition")??"attachment","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"}});
    }
    if (/^(?:editor|admin)\/articles\/[1-9]\d*\/(?:word|acceptance-letter)$/.test(path) && upstream.ok) {
      const kind=path.endsWith("/word")?"application/vnd.openxmlformats-officedocument.wordprocessingml.document":"application/pdf";
      if (!upstream.headers.get("content-type")?.startsWith(kind)) return NextResponse.json({detail:"Invalid document response"},{status:502});
      return new NextResponse(upstream.body,{status:upstream.status,headers:{"Content-Type":kind,"Content-Disposition":upstream.headers.get("content-disposition")??"attachment","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"}});
    }
    if ((/^(?:editor|admin)\/articles\/[1-9]\d*\/pdf$/.test(path) || /^admin\/doi-requests\/[1-9]\d*\/pdf$/.test(path)) && upstream.ok) {
      if (!upstream.headers.get("content-type")?.startsWith("application/pdf")) return NextResponse.json({ detail: "Invalid PDF response" }, { status: 502 });
      return new NextResponse(upstream.body, { status: upstream.status, headers: {
        "Content-Type": "application/pdf", "Content-Disposition": upstream.headers.get("content-disposition") ?? 'attachment; filename="article.pdf"',
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
      } });
    }
    if (/^admin\/editor-journals\/[1-9]\d*\/export$/.test(path) && upstream.ok) {
      if (!upstream.headers.get("content-type")?.startsWith("application/zip")) {
        return NextResponse.json({ detail: "Invalid website export response" }, { status: 502 });
      }
      return new NextResponse(upstream.body, { status: upstream.status, headers: {
        "Content-Type": "application/zip",
        "Content-Disposition": upstream.headers.get("content-disposition") ?? 'attachment; filename="journal-website.zip"',
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
      } });
    }
    if (versionFile && upstream.ok) {
      return new NextResponse(upstream.body, { status: upstream.status, headers: {
        "Content-Type": upstream.headers.get("content-type") ?? "application/octet-stream",
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": upstream.headers.get("content-security-policy") ?? "default-src 'none'",
      } });
    }
    const data = upstream.status === 204 ? null : await upstream.json();
    let response: NextResponse;
    if (path === "auth/login" && upstream.ok) {
      response = NextResponse.json({ message: "Signed in" });
      response.cookies.set(cookieName, data.access_token, {
        httpOnly: true, secure: process.env.COOKIE_SECURE === "true", sameSite: "lax",
        path: "/", maxAge: data.expires_in,
      });
    } else {
      // JSON null is a meaningful result (for example, no journal yet).
      // Only a 204 response must omit its body.
      response = upstream.status === 204
        ? new NextResponse(null, { status: 204 })
        : NextResponse.json(data, { status: upstream.status });
    }
    if ((path === "auth/logout" || path === "auth/login") && upstream.ok) response.cookies.delete(LEGACY_SESSION_COOKIE);
    if (path === "auth/logout" && upstream.ok) response.cookies.delete(cookieName);
    response.headers.set("Cache-Control", "no-store");
    return response;
  } catch {
    return NextResponse.json({ detail: "Backend unavailable. Please try again shortly." }, { status: 502 });
  }
}
export const GET = proxy;
export const POST = proxy;

export const PATCH = proxy;
export const DELETE = proxy;


