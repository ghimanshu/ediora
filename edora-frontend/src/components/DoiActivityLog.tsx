"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
type Activity = { id: number; request_id: number; actor_id: number | null; operation: string; correlation_id: string; created_at: string; details: { stage?: string; method?: string; path?: string; http_status?: number; duration_ms?: number; [key: string]: unknown } };
export default function DoiActivityLog({ requestId }: { requestId: number }) {
  const [items, setItems] = useState<Activity[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const load = useCallback(async () => {
    try { const data = await api(`admin/doi-requests/${requestId}/activities?offset=${offset}&limit=20`); setItems(data.items); setTotal(data.total); setError(""); }
    catch (e) { setError((e as Error).message); } finally { setLoading(false); }
  }, [requestId, offset]);
  useEffect(() => { setLoading(true); const update = () => { if (document.visibilityState !== "hidden") void load(); }; update(); const timer = window.setInterval(update, 10000); return () => window.clearInterval(timer); }, [load]);
  return <section className="doi-activity-log"><div className="doi-admin-toolbar"><div><h3>Article activity log</h3><p className="template-help">{total} events across this article's DOI requests. Credentials and PDF bytes are excluded. Earlier events contain only the details recorded at the time.</p></div><button className="small secondary" onClick={() => void load()}>Refresh activity</button></div>{error && <p className="message error" role="alert">{error}</p>}{loading ? <p role="status">Loading activity...</p> : !items.length ? <p className="doi-empty-state">No activities recorded yet.</p> : <ol className="doi-activity-list">{items.map(item => <li key={item.id}><div className="doi-activity-heading"><strong>{item.operation.replaceAll("_", " ")}</strong><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString()}</time></div><p className="template-help">Request #{item.request_id} &middot; {item.details.stage || "Previous history"} &middot; {item.actor_id ? `Account #${item.actor_id}` : "System"}{item.details.duration_ms !== undefined && ` - ${item.details.duration_ms} ms`}</p>{item.details.method && <p className="doi-activity-endpoint"><code>{item.details.method} {item.details.path}</code>{item.details.http_status !== undefined && <span className={item.details.http_status >= 400 ? "doi-http-error" : ""}>HTTP {item.details.http_status}</span>}</p>}<details><summary>View recorded details</summary>{item.correlation_id && <p className="template-help">Operation ID: {item.correlation_id}</p>}<pre>{JSON.stringify(item.details, null, 2)}</pre></details></li>)}</ol>}<div className="admin-actions"><button className="small secondary" disabled={!offset} onClick={() => setOffset(value => Math.max(0, value - 20))}>Newer events</button><span className="template-help">{total ? `${offset + 1}-${Math.min(offset + 20, total)} of ${total}` : "0 events"}</span><button className="small secondary" disabled={offset + 20 >= total} onClick={() => setOffset(value => value + 20)}>Older events</button></div></section>;
}
