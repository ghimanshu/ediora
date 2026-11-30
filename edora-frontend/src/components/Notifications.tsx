"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
type Notice = { id: number; subject: string; body: string; link: string; is_read: boolean; created_at: string };
type Inbox = { items: Notice[]; total: number; unread_count: number };
const pageSize = 20;
export default function Notifications() {
  const [inbox, setInbox] = useState<Inbox>({ items: [], total: 0, unread_count: 0 });
  const [unread, setUnread] = useState(false);
  const [offset, setOffset] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true; setLoading(true); setError("");
    api(`notifications?unread_only=${unread}&offset=${offset}&limit=${pageSize}`).then(data => { if (live) setInbox(data); }).catch(e => { if (live) setError(e.message); }).finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [unread, offset, refresh]);
  async function mark(item?: Notice) {
    setBusy(true); setError("");
    try {
      await api(item ? `notifications/${item.id}` : "notifications/read-all", item ? { is_read: !item.is_read } : {}, "PATCH");
      setOffset(0); setRefresh(value => value + 1); window.dispatchEvent(new Event("notifications-changed"));
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  return <section><div className="admin-page-heading"><div><h1>Notifications</h1><p>System messages and updates ? {inbox.unread_count} unread</p></div><button disabled={busy || loading || !inbox.unread_count} onClick={() => void mark()}>Mark all as read</button></div><div className="admin-panel"><div className="notification-toolbar"><label>Show<select value={unread ? "unread" : "all"} onChange={e => { setUnread(e.target.value === "unread"); setOffset(0); }}><option value="all">All notifications</option><option value="unread">Unread only</option></select></label><button className="small secondary" disabled={busy || loading} onClick={() => setRefresh(value => value + 1)}>Refresh</button></div>{error && <p className="message error" role="alert">{error}</p>}{loading ? <p role="status">Loading notifications...</p> : <>{!inbox.items.length && <p>No {unread ? "unread " : ""}notifications.</p>}<div className="notification-list">{inbox.items.map(item => <article className={`notification-item${item.is_read ? "" : " unread"}`} key={item.id}><div className="notification-heading"><h2>{!item.is_read && <span className="notification-dot" aria-label="Unread" />}{item.subject}</h2><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString()}</time></div><p>{item.body}</p><div className="admin-actions">{item.link.startsWith("/") && !item.link.startsWith("//") && <Link className="button small secondary" href={item.link} onClick={() => { if (!item.is_read) void mark(item); }}>View details</Link>}<button className="small secondary" disabled={busy} onClick={() => void mark(item)}>{item.is_read ? "Mark as unread" : "Mark as read"}</button></div></article>)}</div>{inbox.total > pageSize && <div className="admin-actions"><button className="small secondary" disabled={busy || offset === 0} onClick={() => setOffset(value => Math.max(0, value - pageSize))}>Previous</button><span>Page {Math.floor(offset / pageSize) + 1} of {Math.ceil(inbox.total / pageSize)}</span><button className="small secondary" disabled={busy || offset + pageSize >= inbox.total} onClick={() => setOffset(value => value + pageSize)}>Next</button></div>}</>}</div></section>;
}
