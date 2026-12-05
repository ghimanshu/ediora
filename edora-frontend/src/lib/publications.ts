export type DoiMetadata = { publication_date: string | null; license: string; creators: { name: string; affiliation: string; orcid: string }[]; keywords: string[]; journal_pages: string; rights_confirmed: boolean };
export const emptyDoiMetadata = (): DoiMetadata => ({ publication_date: null, license: "", creators: [], keywords: [], journal_pages: "", rights_confirmed: false });
export type ArticleStatus = "Submitted" | "Rejected" | "Accepted" | "Approved" | "Published" | "UnPublished";
export type ManagedArticle = { workflow_status:string;has_word:boolean;article_number:string; citation_metadata?: import("@/lib/citation-runtime").CitationMetadata; doi_status: string; article_version: number; source_article_id: number | null; doi_metadata: DoiMetadata; doi: string | null; doi_url: string | null; how_to_cite: string; status: ArticleStatus; submitter_name: string; submitter_email: string; notification_sent: boolean; journal_name: string; created_at: string; id: number; journal_id: number; title: string; authors: string[]; abstract: string; is_published: boolean; volume_id: number | null; volume_title: string | null; issue_id: number | null; issue_title: string | null; issue_number: string | null; has_pdf: boolean; pdf_size: number };
export type ManagedIssue = { automatic?:boolean;source_frequency?:string;period_start?:string|null;period_end?:string|null; id: number; journal_id: number; journal_name: string; volume_id: number; volume_title: string; volume: string; title: string; number: string; status: "Published" | "UnPublished" | "Archived"; is_published: boolean; is_archived: boolean; published_at: string | null; created_at: string; article_ids: number[]; article_count: number };
export type ManagedVolume = { issue_count: number; issue_ids: number[]; article_count: number; published_at: string | null; is_archived: boolean; journal_name: string; created_at: string; id: number; journal_id: number; title: string; volume: string; number: string; is_published: boolean; article_ids: number[] };
export async function pdfBase64(file: File) {
  if (file.size > 10 * 1024 * 1024) throw new Error("PDF must not exceed 10 MB");
  const bytes = new Uint8Array(await file.arrayBuffer());
  const parts: string[] = [];
  for (let index = 0; index < bytes.length; index += 32768) parts.push(String.fromCharCode(...bytes.subarray(index, index + 32768)));
  return btoa(parts.join(""));
}

export type JournalChoice = { frequency?:string; id: number; name: string };
export type PublicationFilters = { journal: string; from: string; to: string; volume?: string; issue?: string };
export function publicationQuery(filters: PublicationFilters) {
  const query = new URLSearchParams();
  if (filters.volume) query.set("volume_id",filters.volume);
  if (filters.issue) query.set("issue_id",filters.issue);
  if (filters.journal) query.set("journal_id", filters.journal);
  if (filters.from) query.set("date_from", filters.from);
  if (filters.to) query.set("date_to", filters.to);
  return query.toString();
}
