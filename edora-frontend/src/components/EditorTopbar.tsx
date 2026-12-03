"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
export default function EditorTopbar() {
  const pathname = usePathname();
  const editing = pathname.match(/^\/dashboard\/(articles|volumes)\/[1-9]\d*\/edit$/);
  const creating = pathname.match(/^\/dashboard\/(articles|volumes)\/new$/);
  if (editing || creating) { const resource = (editing || creating)![1]; return <div className="admin-topbar"><h1 className="editor-topbar-heading">{editing ? "Edit" : "New"} {resource === "articles" ? "article" : "volume"}</h1><Link className="button small secondary" href={`/dashboard/${resource}`}>&larr; Back to {resource}</Link></div>; }
  const page = pathname === "/dashboard/articles" ? { title: "Manage Articles", description: "Create articles with multiple authors and a PDF document", actions: "article-topbar-actions" } : pathname === "/dashboard/volumes" ? { title: "Manage Volumes", description: "Group articles into volumes for your journal", actions: "volume-topbar-actions" } : null;
  return <div className="admin-topbar">{page ? <><div className="editor-topbar-title"><h1 className="editor-topbar-heading">{page.title}</h1><span className="editor-topbar-description">- {page.description}</span></div><div id={page.actions} className="admin-actions editor-topbar-actions"><Link className="button small" href={`${pathname}/new`}>+ New {pathname === "/dashboard/articles" ? "article" : "volume"}</Link></div></> : <><span>Workspace / Editor dashboard</span><span className="admin-access-badge">Editor account</span></>}</div>;
}
