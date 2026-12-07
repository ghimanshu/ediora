"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { journalPreviewDocument, type Journal } from "@/lib/journals";
import JournalStatusBadge from "@/components/JournalStatusBadge";
import JournalDeployments from "@/components/JournalDeployments";
import TemplatePreview from "@/components/TemplatePreview";
import JournalPublishingFields from "@/components/JournalPublishingFields";
import JournalLogo from "@/components/JournalLogo";
import JournalPagesPanel from "@/components/JournalPagesPanel";
import JournalTemplatePanel from "@/components/JournalTemplatePanel";
import {journalPublicationMissing, type JournalInfo} from "@/lib/journals";
type Inspection = Journal & { editor_id: number; editor_name: string; editor_email: string };
export default function AdminJournalViewer({ journalId }: { journalId: number }) {
  const [journal, setJournal] = useState<Inspection | null>(null);
  const [activePage, setActivePage] = useState(0);
  const [info, setInfo] = useState<JournalInfo | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let live = true;
    setLoading(true); setError("");
    api(`admin/editor-journals/${journalId}`).then(data => { if (live) { setJournal(data); setInfo(data.journal_info); setActivePage(data.pages[0]?.id ?? 0); } }).catch(e => { if (live) setError(e.message); }).finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [journalId]);
  async function saveInfo(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!info) return; setSaving(true); setError(""); setMessage("");
    try { const updated:Inspection=await api(`admin/editor-journals/${journalId}/info`,info,"PATCH"); setJournal(updated);setInfo(updated.journal_info);setMessage("Journal information saved."); }
    catch(e){setError((e as Error).message);} finally {setSaving(false);}
  }
  if (loading) return <p role="status">Loading read-only journal…</p>;
  if (error && !journal) return <p className="message error" role="alert">{error}</p>;
  if (!journal) return null;
  function updateJournal(updated:Journal){setJournal(current=>current?{...current,...updated}:current);}
  const page = journal.pages.find(item => item.id === activePage) ?? journal.pages[0];
  return <><Link className="journal-back-link" href="/admin/editor-journals">← All Editor Journals</Link><div className="journal-manager-banner"><div className="journal-banner-info"><div className="journal-banner-title"><h2>{journal.name}</h2><JournalStatusBadge status={journal.status} /></div><p><span>{journal.editor_name}</span><span>{journal.editor_email}</span></p></div><span className="journal-private-badge">Administrator access</span></div>{info&&<section className="admin-panel"><div className="journal-panel-heading"><div><h2>Edit journal information</h2><p>Changes apply to this journal only.</p></div></div>{error&&<p className="message error" role="alert">{error}</p>}{message&&<p className="message" role="status">{message}</p>}<JournalLogo journal={journal} onChanged={updateJournal} scope="admin"/><form onSubmit={saveInfo}><fieldset className="template-fieldset" disabled={saving}><div className="fields"><label className="wide">Journal name *<input required maxLength={150} value={info.journal_name??journal.name} onChange={e=>setInfo({...info,journal_name:e.target.value})}/></label><label className="wide">Description *<textarea required maxLength={2000} value={info.description??""} onChange={e=>setInfo({...info,description:e.target.value})}/></label><label>eISSN<input maxLength={150} value={info.eissn??""} onChange={e=>setInfo({...info,eissn:e.target.value})}/></label></div><JournalPublishingFields info={info} onChange={setInfo} published={journal.status==="Published"} journalId={journal.id} locked={!!journal.editorial_locked_at}/><div className="fields">{([ ["final_decision","Final decision"],["acceptance_rate","Acceptance rate"],["plagiarism","Plagiarism"] ] as const).map(([key,label])=><label key={key}>{label}<input maxLength={150} value={info[key]??""} onChange={e=>setInfo({...info,[key]:e.target.value})}/></label>)}</div>{journalPublicationMissing(info).length>0&&<p className="journal-publication-checklist">Before publishing: {journalPublicationMissing(info).join(", ")}.</p>}<div className="admin-actions"><button disabled={saving}>{saving?"Saving?":"Save journal information"}</button></div></fieldset></form></section>}<JournalDeployments journalId={journalId} admin /><details className="admin-panel"><summary>Edit journal template</summary><JournalTemplatePanel journal={journal} onChanged={updateJournal} scope="admin"/></details><details className="admin-panel"><summary>Edit journal pages</summary><JournalPagesPanel journal={journal} onChanged={updateJournal} scope="admin"/></details><section className="admin-panel"><div className="journal-panel-heading"><div><h2>Editor’s personal template</h2><p>{journal.template_name} · {journal.pages.length} journal pages</p></div><span className="admin-access-badge">Preview</span></div><div className="journal-template-overview"><div><h3>{journal.template_name}</h3><p>{journal.template_description}</p><p className="journal-isolation-note">This is the editor’s independent template copy. Admin viewing does not change the template, pages, or journal status.</p></div><TemplatePreview layout={journal.template_layout} /></div></section>{page && <section className="admin-panel page-preview-panel admin-journal-viewer"><div className="journal-panel-heading"><div><h2>Journal website</h2><p>Read the saved pages using the editor’s template.</p></div><label>Viewing page<select value={page.id} onChange={e => setActivePage(Number(e.target.value))}>{journal.pages.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</select></label></div><div className="admin-journal-page-links" role="group" aria-label="View journal pages">{journal.pages.map(item => <button className="small secondary" aria-pressed={item.id === page.id} key={item.id} onClick={() => setActivePage(item.id)}>{item.title}</button>)}</div><iframe title={`Read-only: ${journal.name} — ${page.title}`} sandbox="" referrerPolicy="no-referrer" srcDoc={journalPreviewDocument(journal, page)} /></section>}</>;
}
