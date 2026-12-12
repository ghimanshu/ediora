export type EditorialBoardMember = { first_name?: string; last_name?: string; official_email?: string; institution?: string; country?: string; role: "Editor-in-Chief" | "Managing Editor" | "Associate Editor" | "Editorial Board Member"; name: string; email: string; phone: string };
export type JournalInfo = { show_author_matrix?: boolean | null; journal_name?:string|null;description?:string|null; journal_level?: "" | "National" | "International"; editorial_board?: EditorialBoardMember[]; languages?: string[]; access?: "" | "Open" | "Gold" | "Premium"; editor_in_chief: string; frequency: string; final_decision: string; acceptance_rate: string; plagiarism: string; language: string; review_process: string; open_access: string; copyright: string; eissn: string };
import { getSectionColors, type TemplateLayout } from "@/lib/templates";
export type JournalPage = { menu_group: "" | "Ethics" | "For Authors"; source_type: "admin" | "editor"; is_active: boolean; id: number; title: string; slug: string; content_html: string; created_at: string; updated_at: string };
export type PageChoice = Pick<JournalPage, "id" | "title" | "slug" | "menu_group">;
export type JournalStatus = "Draft" | "Published" | "NotPublished";
export type Journal = { logo_data_url?: string | null; editorial_locked_at?: string | null; menu_order: string[]; journal_info: JournalInfo; status: JournalStatus; editor_code: string; slug: string; preview_path: string; id: number; name: string; template_name: string; template_description: string; template_layout: TemplateLayout; pages: JournalPage[]; created_at: string; updated_at: string };
function escapeHtml(text: string) { return text.replace(/[&<>"']/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]!)); }
export function journalPreviewDocument(journal: Journal, page: JournalPage) {
  const layout = journal.template_layout;
  const sidebar = layout.menu_position !== "top";
  const main = layout.sections.filter(section => section.type !== "menu");
  const contentRow = main.findIndex(section => section.type === "content") + 1;
  const footerLinks = journal.pages.map(item => `<a href="/${escapeHtml(journal.editor_code)}/${escapeHtml(journal.slug)}/${escapeHtml(item.slug)}">${escapeHtml(item.title)}</a>`).join("");
  const blocks = layout.sections.map((section, index) => {
    const colors = getSectionColors(section);
    const row = !sidebar ? index + 1 : section.type === "menu" ? contentRow : main.findIndex(item => item.type === section.type) + 1;
    const column = !sidebar || !["menu", "content"].includes(section.type) ? "1 / -1" : section.type === "menu" ? (layout.menu_position === "left" ? "1" : "2") : (layout.menu_position === "left" ? "2" : "1");
    const logo = section.type === "header" && journal.logo_data_url ? `<img src="${escapeHtml(journal.logo_data_url)}" alt="${escapeHtml(journal.name)} logo" style="display:block;max-width:240px;max-height:100px;object-fit:contain;margin-bottom:12px">` : "";
    const body = section.type === "content" ? page.content_html : section.type === "menu" ? journal.pages.map(item => `<p>${escapeHtml(item.title)}</p>`).join("") : section.type === "footer" ? `<h2>${escapeHtml(section.title)}</h2><p>${escapeHtml(section.content).replace(/\n/g, "<br>")}</p><nav class="journal-preview-footer-nav" aria-label="Footer navigation">${footerLinks}</nav><p class="journal-powered-by">Powered by <a href="https://journalsetu.com" target="_blank" rel="noopener noreferrer">JournalSetu.com</a></p>` : `${logo}<h2>${escapeHtml(section.title)}</h2><p>${escapeHtml(section.content).replace(/\n/g, "<br>")}</p>`;
    return `<div style="grid-row:${row};grid-column:${column};background:${colors.background_color};color:${colors.text_color};padding:20px;min-width:0">${body}</div>`;
  }).join("");
  return `<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';img-src data:"><style>body{margin:0;font:14px/1.7 system-ui;overflow-wrap:anywhere}.site{display:grid;grid-template-columns:${!sidebar ? "1fr" : layout.menu_position === "left" ? "180px minmax(0,1fr)" : "minmax(0,1fr) 180px"};gap:6px;background:#f3f5f4;padding:6px}h1{font-size:26px}h2{font-size:20px}pre{white-space:pre-wrap}a{color:inherit}.journal-preview-footer-nav{display:flex;flex-wrap:wrap;gap:8px 18px;margin-top:14px}.journal-preview-footer-nav a{text-underline-offset:3px}.journal-powered-by{font-size:11px;margin:12px 0 0;opacity:.8}.journal-powered-by a{font-weight:600}@media(max-width:500px){.site{grid-template-columns:${sidebar ? "minmax(0,1fr) minmax(0,2fr)" : "1fr"}}}</style></head><body><div class="site">${blocks}</div></body></html>`;
}

export type PublicJournal = { author_matrix?: Record<string, number>; logo_data_url?: string | null; inactive_page_slugs: string[]; menu_order: string[]; editor_email: string; journal_info: JournalInfo; name: string; slug: string; editor_code: string; template_layout: TemplateLayout; pages: Pick<JournalPage, "title" | "slug" | "content_html" | "menu_group">[] };

export function journalPublicationMissing(info: JournalInfo) {
  const missing: string[] = [];
  if (!info.journal_level) missing.push("Journal level");
  const board = info.editorial_board ?? [];
  if (!board.length || board.some(member => !member.first_name?.trim() || !member.last_name?.trim() || !member.official_email?.trim() || !member.institution?.trim() || !member.country)) missing.push("Editorial board");
  if (info.journal_level === "International" && new Set(board.map(member=>member.country).filter(Boolean)).size < 2) missing.push("Editors from at least two countries");
  if (!["Monthly", "Bi-monthly", "Quarterly", "Biannually", "Annually"].includes(info.frequency)) missing.push("Frequency");
  if (!(info.languages ?? []).length) missing.push("Language");
  if (!["Single Blind", "Double Blind", "Peer Review"].includes(info.review_process)) missing.push("Review process");
  if (!info.access) missing.push("Access");
  if (!info.copyright?.trim()) missing.push("Copyright");
  return missing;
}
