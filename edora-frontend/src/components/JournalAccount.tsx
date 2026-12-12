"use client";

import { useEffect, useRef } from "react";

type AccountConfig = { api_origin: string; editor_code: string; journal_slug: string; account_page: string };
declare global {
  interface Window {
    JournalSetuAccount?: { mount: (config: AccountConfig, root: HTMLElement | null, nav: HTMLElement | null, articlesNav: HTMLElement | null) => (() => void) | undefined };
  }
}

export default function JournalAccount({ editorCode, journalSlug, accountPage = false }: { editorCode: string; journalSlug: string; accountPage?: boolean }) {
  const root = useRef<HTMLDivElement>(null);
  const nav = useRef<HTMLElement>(null);
  const articlesNav = useRef<HTMLElement>(null);
  useEffect(() => {
    let dispose: (() => void) | undefined;
    let active = true;
    function mount() {
      if (!active) return;
      dispose = window.JournalSetuAccount?.mount({ api_origin: location.origin, editor_code: editorCode, journal_slug: journalSlug, account_page: `/${editorCode}/${journalSlug}/journal-account` }, accountPage ? root.current : null, nav.current, articlesNav.current);
    }
    let script = document.querySelector<HTMLScriptElement>('script[src="/journal-account.js"]');
    if (window.JournalSetuAccount) mount();
    else {
      if (!script) { script = document.createElement("script"); script.src = "/journal-account.js"; script.async = true; document.body.appendChild(script); }
      script.addEventListener("load", mount);
    }
    return () => { active = false; script?.removeEventListener("load", mount); dispose?.(); };
  }, [editorCode, journalSlug, accountPage]);
  return <div className="journal-account-preview"><nav ref={nav} className="journal-account-nav" aria-label="Journal account" /><nav ref={articlesNav} className="journal-account-nav" aria-label="My journal articles" />{accountPage && <div ref={root}><noscript>Enable JavaScript to use your journal account.</noscript></div>}</div>;
}
