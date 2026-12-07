import { redirect } from "next/navigation";
import { currentUser } from "@/lib/session";
import AdminTopbar from "@/components/AdminTopbar";
import AdminNavigation from "@/components/AdminNavigation";
export const dynamic = "force-dynamic";
export default async function AdminLayout({ children }: { children: React.ReactNode }) {
  const user = await currentUser();
  if (!user) redirect("/login");
  if (user.role !== "super_admin") redirect(user.role === "reviewer" ? "/reviewer" : "/dashboard");
  return <div className="admin-shell"><aside className="admin-sidebar"><div className="admin-workspace"><span className="admin-workspace-mark">J</span><div><strong>JournalSetu workspace</strong><span>Super administrator</span></div></div><AdminNavigation /><div className="admin-sidebar-account"><span className="admin-avatar">SA</span><div><strong>Super admin</strong><span>{user.email}</span></div></div></aside><div className="admin-content"><AdminTopbar /><div className="admin-content-body">{children}</div></div></div>;
}
