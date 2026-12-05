import type { Metadata } from "next";
import PortalChrome from "@/components/PortalChrome";
import "./globals.css";
export const metadata: Metadata = { title: "JournalSetu | Your journal. Your publishing workspace.", description: "Create your journal website, organize volumes and articles, and manage your publishing journey with JournalSetu." };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body><PortalChrome>{children}</PortalChrome></body></html>;
}
