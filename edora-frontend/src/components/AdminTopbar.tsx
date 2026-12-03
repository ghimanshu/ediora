"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
export default function AdminTopbar() {
  const pathname = usePathname();
  const queue = pathname === "/admin/doi-requests";
  const workspace = /^\/admin\/doi-requests\/[1-9]\d*$/.test(pathname);
  return <div className="admin-topbar">{queue || workspace ? <><h1 className="admin-page-topbar-heading">{queue ? "Request queue" : "Request workspace"}</h1><div className="doi-topbar-actions">{queue ? <Link className="button small" href="/admin/doi-requests/new">+ New request</Link> : <Link className="button small secondary" href="/admin/doi-requests">&larr; Back to All Requests</Link>}</div></> : <><span>Workspace / Administration</span><span className="admin-access-badge">Super admin access</span></>}</div>;
}
