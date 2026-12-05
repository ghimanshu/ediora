"use client";
import {automaticIssueLabel} from "@/lib/automatic-issues";
import CitationFormats from "@/components/CitationFormats";
import Link from "next/link";
import { Fragment, type ReactNode, FormEvent, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { useRouter } from "next/navigation";
import ArticleBibliographyFields from "@/components/ArticleBibliographyFields";
import ArticleDoiMetadata from "@/components/ArticleDoiMetadata";
import ArticleDoiRequest from "@/components/ArticleDoiRequest";
import { emptyDoiMetadata, type DoiMetadata } from "@/lib/publications";
import { api } from "@/lib/api";
import { pdfBase64, publicationQuery, type JournalChoice, type PublicationFilters, type ManagedArticle, type ArticleStatus, type ManagedVolume, type ManagedIssue } from "@/lib/publications";
type Draft = { doi_metadata: DoiMetadata; doi_url: string | null; how_to_cite: string; volume_id: number | null; issue_id: number | null; journal_id: number; id?: number; title: string; authors: string; abstract: string; status: ArticleStatus; has_pdf: boolean };
function ArticleActionIcon({ action }: { action: "view" | "download" | "edit" | "delete" }) {
  return <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{action === "view" ? <><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" /><circle cx="12" cy="12" r="3" /></> : action === "download" ? <><path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4" /></> : action === "edit" ? <><path d="m16 3 5 5-12 12-6 1 1-6L16 3Zm-2 2 5 5" /></> : <><path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7" /></>}</svg>;
}
export default function ArticleManager({ journals, filters, search, statusFilter, filterPanel, creationOnly = false, editId, scope = "editor" }: { scope?: "editor" | "admin"; editId?: number; creationOnly?: boolean; journals: JournalChoice[]; filters: PublicationFilters; search: string; statusFilter: "" | ArticleStatus; filterPanel: ReactNode }) {
  const router = useRouter();
  const pageBase = scope === "admin" ? "/admin" : "/dashboard";
  const editorOnly = creationOnly || editId !== undefined;
  const [expanded, setExpanded] = useState<Record<number, { abstract?: boolean; citation?: boolean }>>({});
  const [articleTab, setArticleTab] = useState<"basic" | "doi">("basic");
  const [savedDraft, setSavedDraft] = useState("");
  const requestVersion = useRef(0);
  const activeFilters = useRef(filters);
  activeFilters.current = filters;
  const [formVersion, setFormVersion] = useState(0);
  const [articles, setArticles] = useState<ManagedArticle[]>([]);
  const [draft, setDraft] = useState<Draft | null>(() => creationOnly ? { doi_metadata: emptyDoiMetadata(), doi_url: null, how_to_cite: "", volume_id: null, issue_id: null, journal_id: Number(filters.journal) || 0, title: "", authors: "", abstract: "", status: "UnPublished", has_pdf: false } : null);
  const [issues, setIssues] = useState<ManagedIssue[]>([]);
  const [volumes, setVolumes] = useState<ManagedVolume[]>([]);
  const [volumesLoading, setVolumesLoading] = useState(false);
  const [volumeError, setVolumeError] = useState("");
  const [volumeRetry, setVolumeRetry] = useState(0);
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  async function load() {
    const version = ++requestVersion.current;
    setLoading(true);
    try { const query = publicationQuery(activeFilters.current); const items = await api(`${scope}/articles${query ? `?${query}` : ""}`); if (version === requestVersion.current) setArticles(items); }
    catch (e) { if (version === requestVersion.current) setError((e as Error).message); }
    finally { if (version === requestVersion.current) setLoading(false); }
  }
  useEffect(() => { if (!editorOnly) void load(); }, [filters, editorOnly, scope]);
  useEffect(() => {
    if (!editId) return;
    let live = true; setLoading(true); setDraft(null);
    api(`${scope}/articles/${editId}`).then(article => { if (live) open(article); }).catch(e => { if (live) setError(e.message); }).finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [editId, scope]);
  useEffect(() => {
    let live = true;
    const journalId = draft?.journal_id;
    setVolumes([]); setIssues([]); setVolumeError("");
    if (!journalId) { setVolumesLoading(false); return; }
    setVolumesLoading(true);
    Promise.all([api(`${scope}/volumes?journal_id=${journalId}`),api(`${scope}/issues?journal_id=${journalId}`)]).then(([volumes,issues]) => { if (live) { setVolumes(volumes); setIssues(issues); } }).catch(e => { if (live) setVolumeError(e.message); }).finally(() => { if (live) setVolumesLoading(false); });
    return () => { live = false; };
  }, [draft?.journal_id, volumeRetry, scope]);
  function open(article?: ManagedArticle) {
    setDraft(article ? { doi_metadata: article.doi_metadata ?? emptyDoiMetadata(), doi_url: article.doi_url, how_to_cite: article.how_to_cite ?? "", volume_id: article.volume_id, issue_id: article.issue_id, journal_id: article.journal_id, id: article.id, title: article.title, authors: article.authors.join("\n"), abstract: article.abstract, status: article.status, has_pdf: article.has_pdf } : { doi_metadata: emptyDoiMetadata(), doi_url: null, how_to_cite: "", volume_id: null, issue_id: null, journal_id: Number(filters.journal) || 0, title: "", authors: "", abstract: "", status: "UnPublished", has_pdf: false });
    setArticleTab("basic");
    setSavedDraft(article ? JSON.stringify({ doi_metadata: article.doi_metadata ?? emptyDoiMetadata(), doi_url: article.doi_url, how_to_cite: article.how_to_cite ?? "", volume_id: article.volume_id, issue_id: article.issue_id, journal_id: article.journal_id, id: article.id, title: article.title, authors: article.authors.join("\n"), abstract: article.abstract, status: article.status, has_pdf: article.has_pdf }) : "");
    setFormVersion(version => version + 1); setFile(null); setError(""); setMessage("");
  }
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!draft) return;
    setBusy(true); setError(""); setMessage("");
    try {
      if (!draft.journal_id) throw new Error("Choose a journal for this article");
      if (!file && !draft.has_pdf) throw new Error("Upload a PDF for this article");
      const body = { doi_metadata: draft.doi_metadata, how_to_cite: draft.how_to_cite, volume_id: draft.volume_id, ...(scope==="admin"?{issue_id:draft.issue_id}:{}), title: draft.title, authors: draft.authors.split("\n").map(name => name.trim()).filter(Boolean), abstract: draft.abstract, status: draft.status, ...(file ? { pdf_base64: await pdfBase64(file) } : {}) };
      const saved: ManagedArticle = await api(`${scope}/articles${draft.id ? `/${draft.id}` : ""}?journal_id=${draft.journal_id}`, body, draft.id ? "PATCH" : "POST");
      open(saved); setArticleTab(articleTab); setMessage("Article saved.");
      if (!draft.id) router.replace(`${pageBase}/articles/${saved.id}/edit`);
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  async function remove(article: ManagedArticle) {
    if (!window.confirm(`Delete "${article.title}" and its PDF? It will also be removed from its volume.`)) return;
    setBusy(true); setError(""); setMessage("");
    try { await api(`${scope}/articles/${article.id}?journal_id=${article.journal_id}`, undefined, "DELETE"); if (draft?.id === article.id) setDraft(null); setMessage("Article deleted."); await load(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  function toggleDetail(id: number, key: "abstract" | "citation") {
    setExpanded(current => ({ ...current, [id]: { ...current[id], [key]: !current[id]?.[key] } }));
  }
  async function toggleStatus(article: ManagedArticle) {
    setBusy(true); setError("");
    try {
      const updated = await api(`${scope}/articles/${article.id}/status`, { status: article.status === "Published" ? "UnPublished" : "Published" }, "PATCH");
      setArticles(current => current.map(item => item.id === article.id ? updated : item));
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const doiRequirements: string[] = [];
  if (draft) {
    const metadata = draft.doi_metadata;
    if (!draft.abstract.trim()) doiRequirements.push("Add an abstract in Basic information.");
    if (!draft.has_pdf && !file) doiRequirements.push("Upload the final PDF.");
    if (draft.status !== "Published") doiRequirements.push("Publish the article before requesting a DOI.");
    if (!draft.issue_id) doiRequirements.push("Assign an issue in a published or archived volume.");
    if (!metadata.publication_date) doiRequirements.push("Enter the article publication date.");
    else if (metadata.publication_date > new Date().toISOString().slice(0, 10)) doiRequirements.push("Publication date cannot be in the future.");
    if (!metadata.license.trim()) doiRequirements.push("Enter the authorised Zenodo license ID.");
    const authors = draft.authors.split("\n").map(name => name.trim()).filter(Boolean);
    if (!authors.length || metadata.creators.length !== authors.length || metadata.creators.some(c => !c.name.trim())) doiRequirements.push("Provide one DOI creator for every author in the same order.");
    if (!metadata.rights_confirmed) doiRequirements.push("Confirm author details and permission to deposit the PDF.");
  }
  const searchTerm = search.trim().toLowerCase();
  const filtered = articles.filter(article => (!statusFilter || article.status === statusFilter) && [article.title, article.journal_name, ...article.authors, article.volume_title ?? "", article.issue_title ?? "", article.issue_number ?? ""].some(value => value.toLowerCase().includes(searchTerm)));
  return <>{!editorOnly && filterPanel}{error && <p className="message error" role="alert">{error}</p>}{message && <p className="message" role="status">{message}</p>}{draft && <section className="admin-panel publication-editor"><><form onSubmit={save} onInvalidCapture={event => {
    const panel = (event.target as HTMLElement).closest<HTMLElement>("[data-article-panel]");
    if (panel) flushSync(() => setArticleTab(panel.dataset.articlePanel as "basic" | "doi"));
  }}><fieldset className="template-fieldset" disabled={busy}><div className="publication-status-row"><h2>{draft.id ? "Edit article" : "New article"}</h2><label>Article status<select value={draft.status} onChange={e => setDraft({ ...draft, status: e.target.value as ArticleStatus })}><option value="Submitted">Submitted</option><option value="Published">Published</option><option value="UnPublished">UnPublished</option></select></label></div><div className="article-form-tabs" role="tablist" aria-label="Article sections">{([{ id: "basic", label: "Basic Info" }, { id: "doi", label: "DOI & Zenodo" }] as const).map(tab => <button type="button" key={tab.id} id={`article-tab-${tab.id}`} role="tab" aria-selected={articleTab === tab.id} aria-controls={`article-panel-${tab.id}`} tabIndex={articleTab === tab.id ? 0 : -1} onClick={() => setArticleTab(tab.id)} onKeyDown={event => { if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) { event.preventDefault(); const next = event.key === "Home" ? "basic" : event.key === "End" ? "doi" : articleTab === "basic" ? "doi" : "basic"; setArticleTab(next); document.getElementById(`article-tab-${next}`)?.focus(); } }}>{tab.label}</button>)}</div><div role="tabpanel" id="article-panel-basic" aria-labelledby="article-tab-basic" data-article-panel="basic" hidden={articleTab !== "basic"}><div className="fields"><label className="wide">Journal<select required disabled={!!draft.id} value={draft.journal_id} onChange={e => setDraft({ ...draft, journal_id: Number(e.target.value), volume_id: null, issue_id: null })}><option value={0} disabled>Choose one journal</option>{journals.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select><small>Each article belongs to one journal. Its journal cannot be changed after creation.</small></label><label className="wide">Volume<select value={draft.volume_id ?? ""} disabled={!draft.journal_id || volumesLoading || !!volumeError} onChange={e => setDraft({ ...draft, volume_id: e.target.value ? Number(e.target.value) : null, issue_id: null,doi_metadata:{...draft.doi_metadata,publication_date:draft.doi_metadata.publication_date||(e.target.value?new Date().toISOString().slice(0,10):null)} })}><option value="">{volumesLoading ? "Loading volumes..." : "Unassigned"}</option>{volumes.filter(volume => volume.journal_id === draft.journal_id).map(volume => <option key={volume.id} value={volume.id}>{volume.title} - Vol. {volume.volume}{volume.number ? ` No. ${volume.number}` : ""}</option>)}</select><small>{scope==="editor"?"Choose a volume. Its issue is determined automatically from the publication date and journal frequency.":"Choose a volume, then select an issue below."}</small>{volumeError && <span role="alert">{volumeError} <button type="button" className="small secondary" onClick={() => setVolumeRetry(value => value + 1)}>Retry</button></span>}</label>{scope==="admin"?<label className="wide">Issue<select value={draft.issue_id ?? ""} disabled={!draft.volume_id || volumesLoading || !!volumeError} onChange={e => setDraft({ ...draft, issue_id: e.target.value ? Number(e.target.value) : null })}><option value="">{draft.volume_id ? "Unassigned / choose an issue" : "Choose a volume first"}</option>{issues.filter(issue => issue.volume_id === draft.volume_id).map(issue => <option key={issue.id} value={issue.id}>{issue.title} - No. {issue.number} ({issue.status})</option>)}</select><small>Each article belongs to one issue only.</small></label>:<div className="wide journal-publication-checklist"><strong>Automatic issue:</strong> {draft.volume_id?automaticIssueLabel(journals.find(journal=>journal.id===draft.journal_id)?.frequency,draft.doi_metadata.publication_date):"Choose a volume to determine its issue."}</div>}<label className="wide">Article heading<input required maxLength={300} value={draft.title} onChange={e => setDraft({ ...draft, title: e.target.value })} /></label><label>Author names (one per line)<textarea required rows={4} value={draft.authors} onChange={e => setDraft({ ...draft, authors: e.target.value })} placeholder="First author
Second author" /></label><label>PDF document (maximum 10 MB)<input key={formVersion} type="file" accept=".pdf,application/pdf" required={!draft.has_pdf} onChange={e => setFile(e.target.files?.[0] ?? null)} /><small>{draft.has_pdf ? "Leave empty to retain the existing PDF." : "Upload a PDF document."}</small></label><ArticleBibliographyFields dateRequired={scope==="editor"&&!!draft.volume_id} key={formVersion} value={draft.doi_metadata} onChange={value => setDraft({ ...draft, doi_metadata: value })} /><p className="template-help wide">Citation formats are generated automatically from the saved article, author, journal, volume, issue, pages and DOI information.</p><label className="wide">Abstract (required when requesting DOI)<textarea maxLength={10000} value={draft.abstract} onChange={e => setDraft({ ...draft, abstract: e.target.value })} /></label></div></div><div className="article-zenodo-tab" role="tabpanel" id="article-panel-doi" aria-labelledby="article-tab-doi" data-article-panel="doi" hidden={articleTab !== "doi"}><p className="template-help">Zenodo information is compulsory when requesting a DOI. Complete these details and save the article before submitting a request. Basic articles can be saved without a DOI request.</p>{draft.id && scope === "editor" && <ArticleDoiRequest key={draft.id} articleId={draft.id} doiUrl={draft.doi_url} requirements={doiRequirements} unsaved={!!file || JSON.stringify(draft) !== savedDraft} onNewVersion={() => router.push(`${pageBase}/articles`)} />}{scope === "admin" && draft.id && <Link className="button small secondary" href="/admin/doi-requests">Manage DOI requests</Link>}{!draft.id && <p className="article-doi-notice">Save this article first. You can request a DOI from its DOI &amp; Zenodo tab after all required information has been saved.</p>}<ArticleDoiMetadata key={formVersion} showBibliography={false} value={draft.doi_metadata} authors={draft.authors} onChange={value => setDraft({ ...draft, doi_metadata: value })} /></div><div className="admin-actions template-save-actions"><button disabled={busy || volumesLoading || !!volumeError}>{busy ? "Saving PDF…" : "Save article"}</button><button type="button" className="secondary" onClick={() => { if (window.confirm("Discard unsaved article changes?")) { if (editorOnly) router.push(`${pageBase}/articles`); else setDraft(null); } }}>Cancel</button></div></fieldset></form></></section>}
    {editorOnly && !draft && loading && <p role="status">Loading article...</p>}
    {!editorOnly && <section className="admin-panel"><div className="volume-list-summary" role="status">{loading ? "Loading articles..." : `${filtered.length} of ${articles.length} articles`}</div>{loading ? <p role="status">Loading articles...</p> : <><div className="table-scroll article-table-scroll"><table className="article-management-table"><thead><tr><th>Heading</th><th>Journal</th><th>Created</th><th>Authors</th><th>Submitted by</th><th>Volume / Issue</th><th>Status</th><th>DOI</th><th>PDF</th><th>Actions</th></tr></thead><tbody>{filtered.map(article => <Fragment key={article.id}><tr><td data-label="Heading"><Link className="article-heading-link" href={`${pageBase}/articles/${article.id}/edit`}>{article.title}</Link>{article.article_version > 1 && <small className="template-help"> Version {article.article_version}</small>}<div className="article-detail-links">{article.abstract && <button type="button" aria-expanded={!!expanded[article.id]?.abstract} aria-controls={`article-details-${article.id}`} onClick={() => toggleDetail(article.id, "abstract")}>Abstract</button>}{article.citation_metadata && <button type="button" aria-expanded={!!expanded[article.id]?.citation} aria-controls={`article-details-${article.id}`} onClick={() => toggleDetail(article.id, "citation")}>How to Cite</button>}</div></td><td data-label="Journal">{article.journal_name}</td><td data-label="Created">{new Date(article.created_at).toLocaleDateString(undefined, { timeZone: "UTC" })}</td><td data-label="Authors">{article.authors.join(", ")}</td><td data-label="Submitted by">{article.submitter_name || article.submitter_email ? <>{article.submitter_name}{article.submitter_email && <><br /><a href={`mailto:${article.submitter_email}`}>{article.submitter_email}</a></>}</> : <span className="template-help">Not provided</span>}</td><td data-label="Volume / Issue">{article.volume_title ?? "Unassigned"}{article.issue_title && <small className="article-status-caption">{article.issue_title} - No. {article.issue_number}</small>}</td><td data-label="Status"><button type="button" role="switch" aria-checked={article.status === "Published"} aria-label={`Publish ${article.title}`} className="publication-switch" disabled={busy||!!article.workflow_status&&!["Legacy","Approved","Published"].includes(article.workflow_status)} onClick={() => void toggleStatus(article)}><span aria-hidden="true" /></button><small className="article-status-caption">{article.status}</small></td><td data-label="DOI">{article.doi_url ? <><span className="article-status-caption">Registered</span><a className="button small secondary" href={article.doi_url} target="_blank" rel="noopener noreferrer">View</a></> : <span>{article.doi_status || "Not requested"}</span>}</td><td data-label="PDF"><div className="admin-actions article-row-icons">{article.has_pdf && <><a className="button small secondary article-icon-action" title="View PDF" aria-label={`View PDF: ${article.title}`} href={`/api/${scope}/articles/${article.id}/pdf?journal_id=${article.journal_id}&inline=true`} target="_blank" rel="noopener noreferrer"><ArticleActionIcon action="view" /></a><a className="button small secondary article-icon-action" title="Download PDF" aria-label={`Download PDF: ${article.title}`} href={`/api/${scope}/articles/${article.id}/pdf?journal_id=${article.journal_id}`} target="_blank" rel="noopener noreferrer"><ArticleActionIcon action="download" /></a></>}{!article.has_pdf && <span className="template-help">No PDF</span>}</div></td><td data-label="Actions"><div className="admin-actions article-row-icons"><Link className="button small article-icon-action" title="Edit article" aria-label={`Edit article: ${article.title}`} href={`${pageBase}/articles/${article.id}/edit`}><ArticleActionIcon action="edit" /></Link><button className="small danger article-icon-action" title="Delete article" aria-label={`Delete article: ${article.title}`} disabled={busy} onClick={() => void remove(article)}><ArticleActionIcon action="delete" /></button></div></td></tr>{(expanded[article.id]?.abstract || expanded[article.id]?.citation) && <tr className="article-expanded-row" id={`article-details-${article.id}`}><td colSpan={10}><div className="article-expanded-content">{expanded[article.id]?.abstract && <section><h3>Abstract</h3><p>{article.abstract}</p></section>}{expanded[article.id]?.citation && <section><h3>How to Cite</h3><CitationFormats metadata={article.citation_metadata}/></section>}</div></td></tr>}</Fragment>)}</tbody></table></div>{!filtered.length && <p>No articles found for the selected filters.</p>}</>}</section>}</>;
}
