"use client";
import NotificationBadge from "@/components/NotificationBadge";
import Link from "next/link";
import { usePathname } from "next/navigation";
const items = [
  { href: "/dashboard/journal", title: "Journal", detail: "Build your journal website", icon: <><rect x="3" y="3" width="18" height="18" rx="2" /><path d="M3 9h18M9 9v12" /></> },
  { href: "/dashboard/articles", title: "Articles", detail: "Headings, authors & PDFs", icon: <><path d="M14 2H6v20h14V8zM14 2v6h6M8 13h8M8 17h6" /></> },
  { href: "/dashboard/volumes", title: "Volumes", detail: "Create and archive journal volumes", icon: <><rect x="3" y="3" width="18" height="18" rx="2" /><path d="M3 9h18M9 9v12" /></> },
  {href:"/dashboard/announcements",title:"Announcements",detail:"Calls for papers & journal news",icon:<><path d="M3 10v4h4l10 5V5L7 10H3zM7 14l2 7"/></>},
  { href: "/dashboard/emails", title: "Emails", detail: "Customize journal emails", icon: <><path d="M3 5h18v14H3zM3 6l9 7 9-7" /></> },
  { href: "/dashboard/notifications", title: "Notifications", detail: "System messages & updates", icon: <><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" /></> },
];
export default function EditorNavigation() {
  const path = usePathname();
  return <nav className="admin-navigation" aria-label="Editor navigation">{items.map(item => <Link key={item.href} href={item.href} aria-current={path === item.href || ((item.href === "/dashboard/journal" || item.href === "/dashboard/articles" || item.href === "/dashboard/volumes" || item.href === "/dashboard/issues" || item.href === "/dashboard/announcements") && path.startsWith(`${item.href}/`)) ? "page" : undefined}><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" aria-hidden="true">{item.icon}</svg><span><strong>{item.title}{item.href === "/dashboard/notifications" && <NotificationBadge />}</strong></span></Link>)}</nav>;
}
