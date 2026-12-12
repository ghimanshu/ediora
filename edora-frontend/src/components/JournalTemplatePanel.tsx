"use client";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import dynamic from "next/dynamic";
import type { Journal } from "@/lib/journals";
import { api } from "@/lib/api";
import type { WebsiteTemplate } from "@/lib/templates";
import TemplatePreview from "@/components/TemplatePreview";
const JournalTemplateEditor = dynamic(() => import("@/components/JournalTemplateEditor"), { ssr: false, loading: () => <p role="status">Loading template editor...</p> });
const templateSections = [
  { id: "library", title: "Library template", description: "Choose and apply a saved design" },
  { id: "edit", title: "Edit template", description: "Customize this journal's design" },
] as const;
type TemplateSection = typeof templateSections[number]["id"];
export default function JournalTemplatePanel({ journal, onChanged, scope }: { journal: Journal; onChanged: (journal: Journal) => void; scope: "admin" }) {
  const [revision, setRevision] = useState(0);
  const [message, setMessage] = useState("");
  const [activeSection, setActiveSection] = useState<TemplateSection>("library");
  const [visitedSections, setVisitedSections] = useState<Set<TemplateSection>>(() => new Set(["library"]));
  const [templates, setTemplates] = useState<WebsiteTemplate[]>([]);
  const [selectedTemplateId, setSelectedTemplateId] = useState("");
  const [loadingTemplates, setLoadingTemplates] = useState(true);
  const [applyingTemplate, setApplyingTemplate] = useState(false);
  const [templateError, setTemplateError] = useState("");
  const sectionTabs = useRef<(HTMLButtonElement | null)[]>([]);
  const selectedTemplate = templates.find(template => String(template.id) === selectedTemplateId);
  function openSection(section: TemplateSection) {
    setVisitedSections(current => new Set([...current, section]));
    setActiveSection(section);
  }
  function handleTabKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let target = index;
    if (event.key === "ArrowRight") target = (index + 1) % templateSections.length;
    else if (event.key === "ArrowLeft") target = (index - 1 + templateSections.length) % templateSections.length;
    else if (event.key === "Home") target = 0;
    else if (event.key === "End") target = templateSections.length - 1;
    else return;
    event.preventDefault();
    sectionTabs.current[target]?.focus();
    openSection(templateSections[target].id);
  }
  useEffect(() => {
    let active = true;
    async function loadTemplates() {
      setLoadingTemplates(true);
      setTemplateError("");
      try {
        const available: WebsiteTemplate[] = await api("admin/templates");
        if (active) setTemplates(available);
      } catch (error) {
        if (active) setTemplateError((error as Error).message);
      } finally {
        if (active) setLoadingTemplates(false);
      }
    }
    void loadTemplates();
    return () => { active = false; };
  }, []);
  async function applySelectedTemplate() {
    if (!selectedTemplate || !window.confirm(`Replace this journal's current design with "${selectedTemplate.name}"? Custom template styling will be replaced; journal information and pages will be kept.`)) return;
    setApplyingTemplate(true);
    setTemplateError("");
    setMessage("");
    try {
      const updated: Journal = await api(`admin/editor-journals/${journal.id}/template`, {
        name: selectedTemplate.name,
        description: selectedTemplate.description,
        layout: selectedTemplate.layout,
      }, "PATCH");
      onChanged(updated);
      setRevision(value => value + 1);
      setMessage(`Applied "${selectedTemplate.name}". Journal information and pages were kept.`);
    } catch (error) {
      setTemplateError((error as Error).message);
    } finally {
      setApplyingTemplate(false);
    }
  }
  return <>
    {message && <p className="message" role="status">{message}</p>}
    <div className="journal-section-tabs journal-template-subtabs" role="tablist" aria-label="Template options">
      {templateSections.map((section, index) => <button key={section.id} ref={element => { sectionTabs.current[index] = element; }} type="button" role="tab" id={`admin-journal-template-tab-${section.id}`} aria-controls={`admin-journal-template-panel-${section.id}`} aria-selected={activeSection === section.id} tabIndex={activeSection === section.id ? 0 : -1} disabled={applyingTemplate} onClick={() => openSection(section.id)} onKeyDown={event => handleTabKeyDown(event, index)}><span><strong>{section.title}</strong><small>{section.description}</small></span></button>)}
    </div>
    <div role="tabpanel" id="admin-journal-template-panel-library" aria-labelledby="admin-journal-template-tab-library" hidden={activeSection !== "library"} className="journal-section-panel">
      {visitedSections.has("library") && <section className="admin-panel">
        <div className="journal-panel-heading"><div><h2>Library template</h2><p>Choose and preview a saved design before applying it to this journal.</p></div></div>
        {templateError && <p className="message error" role="alert">{templateError}</p>}
        <div className="journal-template-overview">
          <div><span className="journal-private-badge">Currently applied</span><h3>{journal.template_name}</h3><p>{journal.template_description || "No description provided."}</p><p>This is the design currently saved for this journal; it may differ from its original library template if it has been edited.</p></div>
          <TemplatePreview layout={journal.template_layout} compactInfo />
        </div>
        <div className="fields">
          <label>Choose a template
            <select value={selectedTemplateId} onChange={event => setSelectedTemplateId(event.target.value)} disabled={loadingTemplates || applyingTemplate}>
              <option value="">{loadingTemplates ? "Loading templates…" : "Select a template"}</option>
              {templates.map(template => <option key={template.id} value={template.id}>{template.name}</option>)}
            </select>
          </label>
        </div>
        {selectedTemplate && <><p>{selectedTemplate.description}</p><TemplatePreview layout={selectedTemplate.layout} compactInfo /></>}
        {!loadingTemplates && templates.length === 0 && !templateError && <p>No website templates are available.</p>}
        <div className="admin-actions"><button type="button" disabled={!selectedTemplate || applyingTemplate || loadingTemplates} onClick={() => void applySelectedTemplate()}>{applyingTemplate ? "Applying…" : "Apply selected template"}</button></div>
      </section>}
    </div>
    <div role="tabpanel" id="admin-journal-template-panel-edit" aria-labelledby="admin-journal-template-tab-edit" hidden={activeSection !== "edit"} className="journal-section-panel">
      {visitedSections.has("edit") && <JournalTemplateEditor key={`${journal.id}-${revision}-${journal.name}-${journal.journal_info.description??""}`} journal={journal} scope={scope} onCancel={() => { setRevision(value => value + 1); setMessage(""); }} onSaved={updated => { onChanged(updated); setRevision(value => value + 1); setMessage("Journal template saved."); }} />}
    </div>
  </>;
}
