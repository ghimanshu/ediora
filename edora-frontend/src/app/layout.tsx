import type { Metadata } from "next";
import Script from "next/script";
import PortalChrome from "@/components/PortalChrome";
import "./globals.css";
export const metadata: Metadata = { title: "JournalSetu | Your journal. Your publishing workspace.", description: "Create your journal website, organize volumes and articles, and manage your publishing journey with JournalSetu." };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><head><Script id="google-tag-init" strategy="beforeInteractive">{`window.dataLayer = window.dataLayer || []; function gtag(){dataLayer.push(arguments);} gtag('js', new Date());`}</Script><Script id="google-tag-manager" strategy="beforeInteractive" src="https://www.googletagmanager.com/gtm.js?id=GTM-KJBMP395" /></head><body><PortalChrome>{children}</PortalChrome></body></html>;
}
