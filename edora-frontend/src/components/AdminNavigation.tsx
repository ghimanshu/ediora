"use client";
import NotificationBadge from "@/components/NotificationBadge";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
const groups = [
  { title: "Publishing", items: [
    { href: "/admin/editor-journals", title: "Journal", detail: "View editor journals", icon: "pages" },
    { href: "/admin/articles", title: "Articles", detail: "Manage issue articles", icon: "pages" },
    { href: "/admin/doi-requests", title: "DOI Requests", detail: "Zenodo registration queue", icon: "pages" },
    { href: "/admin/volumes", title: "Volumes", detail: "Manage journal volumes", icon: "templates" },
    { href: "/admin/issues", title: "Issues", detail: "Manage volume issues", icon: "pages" },
    { href: "/admin/announcements", title: "Announcements", detail: "Manage journal announcements", icon: "pages" },
  ] },
  { title: "People", items: [
    { href: "/admin/editor-approvals", title: "Editor approvals", detail: "Review editor registrations", icon: "users" },
    { href: "/admin", title: "Users", detail: "Manage users", icon: "users" },
  ] },
  { title: "Setup", items: [
    { href: "/admin/templates", title: "Website Templates", detail: "Manage website templates", icon: "templates" },
    { href: "/admin/pages", title: "Pages", detail: "Manage web pages", icon: "pages" },
    { href: "/admin/pdf-templates", title: "PDF Templates", detail: "Manage publication PDF templates", icon: "templates" },
    { href: "/admin/emails", title: "Emails", detail: "Manage email templates", icon: "pages" },
  ] },
  { title: "Updates", items: [
    { href: "/admin/notifications", title: "Notifications", detail: "System messages & updates", icon: "notifications" },
  ] },
];
function Icon({ name }: { name: string }) {
  return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{name === "notifications" ? <><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" /></> : name === "users" ? <><circle cx="9" cy="8" r="3" /><path d="M3 21v-2a6 6 0 0 1 12 0v2M16 5a3 3 0 0 1 0 6m3 10v-2a6 6 0 0 0-3-5" /></> : name === "templates" ? <><rect x="3" y="3" width="18" height="18" rx="2" /><path d="M3 9h18M9 9v12" /></> : <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 13h8M8 17h6" /></>}</svg>;
}
export default function AdminNavigation() {
  const pathname = usePathname();
  const [openGroups, setOpenGroups] = useState<string[]>(() => groups.map(group => group.title));
  useEffect(() => {
    const active = groups.find(group => group.items.some(item => pathname === item.href || (item.href !== "/admin" && pathname.startsWith(`${item.href}/`))));
    if (active) setOpenGroups(current => current.includes(active.title) ? current : [...current, active.title]);
  }, [pathname]);
  return <div className="admin-nav-groups">{groups.map(group => {
    const id = `admin-group-${group.title.toLowerCase()}`;
    const expanded = openGroups.includes(group.title);
    return <section className="admin-nav-group" key={group.title}><button type="button" className="admin-nav-toggle" id={`${id}-label`} aria-expanded={expanded} aria-controls={id} onClick={() => setOpenGroups(current => expanded ? current.filter(title => title !== group.title) : [...current, group.title])}><span>{group.title}</span><svg aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d={expanded ? "m6 15 6-6 6 6" : "m6 9 6 6 6-6"} /></svg></button><nav id={id} className="admin-navigation" aria-labelledby={`${id}-label`} hidden={!expanded}>{group.items.map(item => <Link key={item.href} href={item.href} aria-current={(pathname === item.href || (item.href !== "/admin" && pathname.startsWith(`${item.href}/`))) ? "page" : undefined}><Icon name={item.icon} /><span><strong>{item.title}{item.href === "/admin/notifications" && <NotificationBadge />}</strong></span></Link>)}</nav></section>;
  })}</div>;
}

