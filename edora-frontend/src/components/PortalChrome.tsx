"use client";
import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import Header from "@/components/Header";
import { api } from "@/lib/api";
export default function PortalChrome({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [notice, setNotice] = useState<{ subject: string; body: string; link: string } | null>(null);
  useEffect(() => { let live = true; api("notifications?unread_only=true&limit=1").then((data) => { if (live && data.items?.[0]) setNotice(data.items[0]); }).catch(() => {}); return () => { live = false; }; }, [pathname]);
  if (/^\/[a-z0-9]{8}\/[a-z0-9]+(?:-[a-z0-9]+)*\/[^/]+\/?$/.test(pathname)) return <>{children}</>;
  const authPage = ["/login", "/register", "/register/editor", "/register/reviewer", "/verify-email", "/resend-verification"].includes(pathname);
  const mainClass = authPage ? "auth-main" : pathname === "/" ? "journalsetu-home-main" : pathname === "/pricing" ? "journalsetu-pricing-main" : undefined;
  return <><Header /><main className={mainClass}>{children}</main><footer><Link className="brand journalsetu-brand" href="/">JournalSetu</Link><p>A bridge from research to readership.</p><nav className="platform-footer-links" aria-label="Policies and help"><Link href="/disclaimer">Disclaimer</Link><Link href="/terms-and-conditions">Terms &amp; Conditions</Link><Link href="/privacy-policy">Privacy Policy</Link><Link href="/faq">FAQ</Link></nav><small>© {new Date().getFullYear()} JournalSetu · Editor portal</small></footer></>;
}
