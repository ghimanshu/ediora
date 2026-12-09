"use client";
import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { newTemplate, type TemplateInput, type WebsiteTemplate } from "@/lib/templates";
import TemplateEditor from "@/components/TemplateEditor";

export default function AdminTemplateEditorPage({ templateId }: { templateId?: number }) {
  const router = useRouter();
  const [draft, setDraft] = useState<TemplateInput | null>(templateId === undefined ? newTemplate() : null);
  const [loading, setLoading] = useState(templateId !== undefined);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (templateId === undefined) return;
    let active = true;
    setLoading(true);
    setError("");
    api("admin/templates")
      .then((templates: WebsiteTemplate[]) => {
        if (!active) return;
        const template = templates.find(item => item.id === templateId);
        if (!template) throw new Error("Template not found.");
        setDraft(structuredClone({ name: template.name, description: template.description, layout: template.layout }));
      })
      .catch(e => { if (active) setError((e as Error).message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [templateId]);

  function cancel() {
    if (window.confirm("Discard your unsaved template changes?")) router.push("/admin/templates");
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draft || busy) return;
    setBusy(true);
    setError("");
    try {
      await api(templateId === undefined ? "admin/templates" : `admin/templates/${templateId}`, draft, templateId === undefined ? "POST" : "PATCH");
      router.push("/admin/templates");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return <section>
    <div className="admin-page-heading">
      <div><span className="eyebrow">Website management</span><h1>{templateId === undefined ? "Create template" : "Edit template"}</h1><p>Customize the layout, content, colors, and typography.</p></div>
      <button type="button" className="secondary" disabled={busy} onClick={cancel}>Back to templates</button>
    </div>
    {error && <p className="message error" role="alert">{error}</p>}
    {loading ? <p role="status">Loading template…</p> : draft && <TemplateEditor draft={draft} busy={busy} editing={templateId !== undefined} onChange={setDraft} onSave={save} onCancel={cancel} />}
  </section>;
}
