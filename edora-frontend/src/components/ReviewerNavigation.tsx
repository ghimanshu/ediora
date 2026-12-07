"use client";
import Link from "next/link";
import {usePathname} from "next/navigation";
import NotificationBadge from "@/components/NotificationBadge";
export default function ReviewerNavigation(){const path=usePathname();return <nav className="admin-navigation" aria-label="Reviewer navigation"><Link href="/reviewer" aria-current={path==="/reviewer"||path.startsWith("/reviewer/articles/")?"page":undefined}><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true"><path d="M14 2H6v20h14V8zM14 2v6h6M8 13h8M8 17h6"/></svg><strong>Articles</strong></Link><Link href="/reviewer/notifications" aria-current={path==="/reviewer/notifications"?"page":undefined}><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/></svg><strong>Notifications <NotificationBadge/></strong></Link></nav>;}
