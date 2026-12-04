"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
export default function EditorTopbar() {
  const pathname = usePathname();
  const editing = pathname.match(/^\/dashboard\/(articles|volumes|issues)\/[1-9]\d*\/edit$/);
  const creating = pathname.match(/^\/dashboard\/(articles|volumes|issues)\/new$/);
  if (editing || creating) { const resource = (editing || creating)![1]; return <div className="admin-topbar"><h1 className="editor-topbar-heading">{editing ? "Edit" : "New"} {resource === "articles" ? "article" : resource === "issues" ? "issue" : "volume"}</h1><Link className="button small secondary" href={`/dashboard/${resource}`}>&larr; Back to {resource}</Link></div>; }
  const page = pathname === "/dashboard/articles" ? { title: "Manage Articles", description: "Create articles with multiple authors and a PDF document", actions: "article-topbar-actions" } : pathname === "/dashboard/volumes" ? { title: "Manage Volumes", description: "Organize issues within journal volumes", actions: "volume-topbar-actions" } : pathname === "/dashboard/issues" ? { title: "Manage Issues", description: "Assign journal articles to volume issues", actions: "issue-topbar-actions" } : null;
  return <div className="admin-topbar">{page ? <><div className="editor-topbar-title"><h1 className="editor-topbar-heading">{page.title}</h1><span className="editor-topbar-description">- {page.description}</span></div><div id={page.actions} className="admin-actions editor-topbar-actions"><Link className="button small" href={`${pathname}/new`}>+ New {pathname === "/dashboard/articles" ? "article" : pathname === "/dashboard/issues" ? "issue" : "volume"}</Link></div></> : <><span>Workspace / Editor dashboard</span><span className="admin-access-badge">Editor account</span></>}</div>;
}
