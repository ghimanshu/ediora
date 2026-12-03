"use client";
import { useState, type FormEvent } from "react";
import ArticleDoiMetadata from "@/components/ArticleDoiMetadata";
import { type DoiMetadata } from "@/lib/publications";
export default function DoiCorrectionForm({ requestId, metadata, busy, submit }: { requestId: number; metadata: Record<string, unknown>; busy: boolean; submit: (body: object) => Promise<void> }) {
  const [title, setTitle] = useState(String(metadata.title || ""));
  const [abstract, setAbstract] = useState(String(metadata.description || "").replace(/<br\s*\/?>/gi, "\n").replace(/<[^>]+>/g, ""));
  const [reason, setReason] = useState("");
  const [info, setInfo] = useState<DoiMetadata>({
    publication_date: String(metadata.publication_date || ""), license: String(metadata.license || ""),
    creators: ((metadata.creators || []) as DoiMetadata["creators"]).map(c => ({ name: c.name, affiliation: c.affiliation || "", orcid: c.orcid || "" })),
    keywords: (metadata.keywords || []) as string[], journal_pages: String(metadata.journal_pages || ""), rights_confirmed: false,
  });
  async function save(event: FormEvent) {
    event.preventDefault();
    if (window.confirm("Publish this metadata correction on the existing Zenodo record? Its DOI and deposited PDF will be retained.")) await submit({ confirm_publish: true, title, abstract, metadata: info, reason });
  }
  return <details className="doi-correction"><summary>Correct published metadata</summary><p className="template-help">Correct descriptive metadata on the same DOI. For changes to the scholarly manuscript, create a new article version from the editor dashboard.</p><form onSubmit={save}><fieldset disabled={busy} className="template-fieldset"><label htmlFor={`doi-title-${requestId}`}>Article title<input id={`doi-title-${requestId}`} required maxLength={300} value={title} onChange={e => setTitle(e.target.value)} /></label><label>Abstract<textarea required maxLength={10000} value={abstract} onChange={e => setAbstract(e.target.value)} /></label><ArticleDoiMetadata value={info} authors={info.creators.map(c => c.name).join("\n")} onChange={setInfo} /><label>Reason for correction<textarea required minLength={10} maxLength={1000} value={reason} onChange={e => setReason(e.target.value)} /></label><button disabled={!info.rights_confirmed}>Approve metadata correction</button></fieldset></form></details>;
}
