"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { WebsiteTemplate } from "@/lib/templates";
import TemplatePreview from "@/components/TemplatePreview";
export default function TemplateManagement() {
  const router = useRouter();
  const [templates, setTemplates] = useState<WebsiteTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  async function load() {
    setLoading(true); setError("");
    try { setTemplates(await api("admin/templates")); }
    catch (e) { setError((e as Error).message); }
    finally { setLoading(false); }
  }
  useEffect(() => { void load(); }, []);
  async function remove(template: WebsiteTemplate) {
    if (!window.confirm(`Permanently delete "${template.name}"? This cannot be undone.`)) return;
    setBusy(true); setError(""); setMessage("");
    try {
      await api(`admin/templates/${template.id}`, undefined, "DELETE");
      setTemplates(current => current.filter(item => item.id !== template.id));
      setMessage(`Template "${template.name}" deleted.`);
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  return <>
    <div className="template-library-toolbar"><span>{templates.length} saved templates</span><div className="admin-actions"><button className="secondary" disabled={busy || loading} onClick={() => void load()}>Refresh</button><button disabled={busy || loading} onClick={() => router.push("/admin/templates/new")}>+ Create template</button></div></div>
    {error && <p className="message error" role="alert">{error}</p>}{message && <p className="message" role="status">{message}</p>}
    {loading ? <p role="status">Loading templates…</p> : <div className="template-library">{templates.map(template => <article className="admin-panel template-card" key={template.id}><TemplatePreview layout={template.layout} compactInfo /><div className="template-card-heading"><h2>{template.name}</h2><div className="admin-actions"><button className="small" disabled={busy} onClick={() => router.push(`/admin/templates/${template.id}`)}>Edit template</button><button type="button" className="small danger" disabled={busy} aria-label={`Delete template ${template.name}`} onClick={() => void remove(template)}>Delete</button></div></div><p>{template.description}</p><small>Updated {new Date(template.updated_at).toLocaleDateString()}</small></article>)}{!templates.length && !error && <p>No templates yet. Create your first website template.</p>}</div>}
  </>;
}
