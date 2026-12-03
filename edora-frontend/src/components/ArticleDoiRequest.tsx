"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
type Summary = { id: number; status: string; doi_url: string | null };
export default function ArticleDoiRequest({ articleId, doiUrl, onNewVersion, requirements = [], unsaved = false }: { requirements?: string[]; unsaved?: boolean; onNewVersion?: (id: number) => void; articleId: number; doiUrl: string | null }) {
  const [request, setRequest] = useState<Summary | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const refresh = useCallback(async () => {
    try { setRequest(await api(`editor/articles/${articleId}/doi-request`)); setError(""); }
    catch (e) { setError((e as Error).message); } finally { setLoading(false); }
  }, [articleId]);
  useEffect(() => {
    let live = true; setLoading(true);
    const update = () => { if (live && document.visibilityState !== "hidden") void refresh(); };
    update(); const timer = window.setInterval(update, 10000);
    return () => { live = false; window.clearInterval(timer); };
  }, [refresh]);
  async function submit() {
    if (unsaved || requirements.length) return;
    if (!window.confirm("Request DOI registration for this saved article? An admin will review and initiate publication of the approved PDF on Zenodo.")) return;
    setBusy(true); setError("");
    try { setRequest(await api(`editor/articles/${articleId}/doi-request`, {})); window.dispatchEvent(new Event("notifications-changed")); }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  async function newVersion() {
    if (!window.confirm("Create a new scholarly version? The registered article and its DOI remain unchanged. Upload a revised PDF, review metadata and publish the new version before requesting its DOI.")) return;
    setBusy(true); setError("");
    try { const result = await api(`editor/articles/${articleId}/new-version`, {}); onNewVersion?.(result.id); }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const url = doiUrl || request?.doi_url;
  return <div className="article-doi-request"><strong>DOI registration</strong>{url ? <a href={url} target="_blank" rel="noopener noreferrer">{url}</a> : <span className="template-help">{loading ? "Loading request..." : request ? `${request.status} ? Request #${request.id}` : "Save DOI metadata below before requesting."}</span>}{!url && !request && <button type="button" className="small secondary" disabled={busy || loading || unsaved || requirements.length > 0} onClick={() => void submit()}>Request DOI</button>}<button type="button" className="small secondary" disabled={busy || loading} onClick={() => void refresh()}>Refresh status</button>{(url || request?.status === "Test completed") && <button type="button" className="small secondary" disabled={busy} onClick={() => void newVersion()}>Create scholarly version</button>}{!url && !request && (unsaved || requirements.length > 0) && <div className="article-doi-requirements"><strong>Required before requesting a DOI</strong><ul>{requirements.map(item => <li key={item}>{item}</li>)}{unsaved && <li>Save your article changes, then reopen this tab to request the DOI for the saved version.</li>}</ul></div>}{error && <p className="message error" role="alert">{error}</p>}</div>;
}
