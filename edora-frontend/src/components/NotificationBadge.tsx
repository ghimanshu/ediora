"use client";
import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { api } from "@/lib/api";
export default function NotificationBadge() {
  const [count, setCount] = useState(0);
  const path = usePathname();
  useEffect(() => {
    let live = true;
    const refresh = () => { if (document.visibilityState === "hidden") return; api("notifications?limit=1").then(data => { if (live) setCount(data.unread_count); }).catch(() => {}); };
    refresh();
    const timer = setInterval(refresh, 30000);
    window.addEventListener("notifications-changed", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => { live = false; clearInterval(timer); window.removeEventListener("notifications-changed", refresh); document.removeEventListener("visibilitychange", refresh); };
  }, [path]);
  return count > 0 ? <span className="notification-count" aria-label={`${count} unread notifications`}>{count > 99 ? "99+" : count}</span> : null;
}
