"use client";
import { useState } from "react";
import type { DoiMetadata } from "@/lib/publications";
export default function ArticleBibliographyFields({ value, onChange }: { value: DoiMetadata; onChange: (value: DoiMetadata) => void }) {
  const [keywords, setKeywords] = useState(() => value.keywords.join(", "));
  return <><label>Pages / Article number (optional)<input maxLength={100} value={value.journal_pages} placeholder="e.g. 12-20 or Article 104" onChange={event => onChange({ ...value, journal_pages: event.target.value })} /></label><label>Keywords (optional)<input value={keywords} maxLength={3000} placeholder="Separate keywords with commas" onChange={event => { setKeywords(event.target.value); onChange({ ...value, keywords: event.target.value.split(",").map(keyword => keyword.trim()).filter(Boolean) }); }} /><small>Enter keywords separated by commas.</small></label></>;
}
