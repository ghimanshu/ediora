# Zenodo DOI Integration Guide

JournalSetu admin portal — Implementation specification — 3 December 2026

Publish accepted articles through your FastAPI backend, deposit the final PDF in Zenodo, and store the returned DOI in PostgreSQL. Next.js displays progress and the resulting DOI without receiving Zenodo credentials.

Scope: initial Zenodo integration, followed by a future Crossref cutover for new articles. This is an implementation guide, not a tested integration against a live account. API routes under /api/admin are proposed JournalSetu routes; /api/deposit routes belong to Zenodo.

A Zenodo DOI identifies the deposited record and resolves to Zenodo. It does not become a redirect to your own journal page. Your portal can display the DOI and retain its own article page and PDF.

[Source: Zenodo record model and DOI assignment](https://help.zenodo.org/docs/deposit/about-records/)

## 1. Account and environment setup

Create a Zenodo account, verify its email, and create a personal access token under Applications. Enable deposit:write and deposit:actions. Create a separate sandbox account and token for testing.

```dotenv
ZENODO_BASE_URL=https://sandbox.zenodo.org
ZENODO_ACCESS_TOKEN=<secret>
ZENODO_USER_AGENT=JournalSetu/1.0 (+https://your-domain.com; support@your-domain.com)
```

Production base URL: https://zenodo.org. Store the token only in backend secrets. Never expose it through NEXT_PUBLIC variables, browser storage, query strings, frontend responses, or logs. Sandbox DOIs must never appear on public production articles.

[Source: Zenodo API authentication, sandbox and deposition reference](https://developers.zenodo.org/)

## 2. Admin actions and validation

```http
POST /api/admin/articles/{article_id}/doi/prepare
POST /api/admin/articles/{article_id}/publish
GET  /api/admin/articles/{article_id}/doi
```

Require admin/editor authorisation for the article’s journal. Validate acceptance, author details, abstract, final publication metadata, licence authorisation and absence of an existing DOI. Lock the article/version against concurrent publishing jobs. Return 202 with an operation ID and execute work in a durable worker.

## 3. Create the deposition

Send this request from FastAPI. BASE means the selected Zenodo base URL throughout this guide.

```http
POST {BASE}/api/deposit/depositions
Authorization: Bearer {TOKEN}
User-Agent: {USER_AGENT}
Content-Type: application/json

{}
```

Expect 201. Immediately persist response.id and response.links.bucket before continuing. Reuse the same deposition on retries. Values in angle brackets throughout this document are placeholders, not live identifiers.

## 4. Add metadata and reserve the DOI

```http
PUT {BASE}/api/deposit/depositions/{deposition_id}
Authorization: Bearer {TOKEN}
User-Agent: {USER_AGENT}
Content-Type: application/json
```

```json
{
  "metadata": {
    "title": "Artificial Intelligence Adoption in Small Enterprises",
    "upload_type": "publication",
    "publication_type": "article",
    "publication_date": "2026-12-03",
    "creators": [
      {
        "name": "Sharma, Ananya",
        "affiliation": "Example Research Institute"
      }
    ],
    "description": "<p>Study of AI adoption in small enterprises.</p>",
    "access_right": "open",
    "license": "cc-by",
    "keywords": [
      "Artificial intelligence",
      "Small enterprises"
    ],
    "journal_title": "Your Actual Journal Title",
    "journal_volume": "1",
    "journal_issue": "1",
    "journal_pages": "1-12",
    "prereserve_doi": true
  }
}
```

Replace examples with actual values. Omit optional fields that do not apply. Use the article authors as creators, not the administrator performing the deposit. Select the licence authorised by the authors and journal. Do not set metadata.doi when requesting a new DOI.

## 5. Save the reservation and create the PDF

```text
reserved_doi = response.metadata.prereserve_doi.doi
doi_status = "doi_reserved"
```

If the draft already contains a reservation, retain it. A reserved identifier is not yet active. Use it to generate the final article PDF, including the citation URL https://doi.org/{reserved_doi}. Keep a copy of that exact PDF in your own storage.

[Source: reserving a DOI before publishing an upload](https://help.zenodo.org/docs/deposit/create-new-upload/)

## 6. Upload the final file

```http
PUT {bucket_url}/article-ART-000123-v1.pdf
Authorization: Bearer {TOKEN}
User-Agent: {USER_AGENT}
Content-Type: application/pdf

<raw PDF bytes>
```

Use the bucket URL returned by Zenodo. Send binary bytes rather than JSON, base64 or a multipart form. URL-encode the filename. Before sending credentials, validate that the destination is HTTPS on the configured Zenodo host; do not accept a bucket URL from the browser.

Persist the filename, local storage key, byte size, locally calculated SHA-256, returned file details and preparation timestamp. Retrieve the draft and confirm the intended file is present before setting ready_to_publish.

## 7. Admin preview

Show the final PDF, authors, journal metadata, publication date, licence and reserved DOI. Label the identifier “Reserved — not yet active”. The Publish article action should refer to the same prepared article version and immutable PDF checksum.

If the article text or metadata changes during preparation, invalidate the preview and prepare again before publication. Do not silently publish a different version from the one reviewed by the editor.

## 8. Publish the prepared deposition

```http
POST {BASE}/api/deposit/depositions/{deposition_id}/actions/publish
Authorization: Bearer {TOKEN}
User-Agent: {USER_AGENT}

No request body
```

Expect 202. Record the attempt and move to publishing. Do not treat request acceptance alone as proof that the DOI resolves.

## 9. Confirm publication and DOI resolution

```http
GET {BASE}/api/deposit/depositions/{deposition_id}
Authorization: Bearer {TOKEN}
User-Agent: {USER_AGENT}
```

Check submitted and state, then capture the published DOI and record fields. If processing is incomplete, poll with bounded backoff. Preserve the returned values rather than constructing a DOI from a record number.

```text
doi = response.doi
doi_url = response.doi_url
zenodo_record_id = response.record_id
zenodo_record_url = response.record_url
```

Keep zenodo_published separate from doi_verified. A verification job checks DOI resolution and retries transient propagation delays. Do not create another deposition because DOI activation is delayed. If a response differs from the documented schema, retain the raw response and reconcile rather than guessing identifiers.

## 10. Database mapping

| Field / group | Purpose |
| --- | --- |
| article_id; article_version | Identify the exact article version. |
| doi_provider; doi_registration_agency | zenodo; datacite. |
| doi_environment | sandbox or production; never mix them. |
| doi_status; operation_id | Workflow checkpoint and job identifier. |
| zenodo_deposition_id; zenodo_bucket_url | Resume draft and file operations. |
| reserved_doi; doi; doi_url | Separate reservation from published identity. |
| zenodo_record_id; zenodo_record_url | Published repository record. |
| metadata_snapshot; provider_response | JSONB audit data, with secrets removed. |
| pdf_storage_key; pdf_sha256; pdf_filename | Identify the deposited file. |
| prepared_by; prepared_at; published_at | Audit preparation and publication. |
| doi_verified_at; last_attempt_at | Track verification and recovery. |
| attempt_count; last_error | Track failures without losing progress. |

Use a separate article_doi_registrations table. Add a unique constraint on (article_id, article_version, doi_provider, doi_environment), and a further application/database rule preventing multiple primary DOIs across providers for the same version. Do not hold a database transaction open during network calls.

## 11. Internal status response and UI

```json
{
  "article_id": "ART-000123",
  "article_version": 1,
  "doi_provider": "zenodo",
  "doi_environment": "production",
  "doi_status": "doi_verified",
  "doi": "<published DOI>",
  "doi_url": "<returned DOI URL>",
  "zenodo_record_url": "<returned public record URL>"
}
```

Public APIs should expose only publication fields, not provider credentials, private draft links, raw responses or internal errors. Publish the local article only according to the chosen policy: after external publication confirmation, optionally showing DOI verification as pending.

```tsx
<a href={article.doi_url} target="_blank"
   rel="noopener noreferrer">
  DOI: {article.doi}
</a>
```

## 12. States and retry handling

Recommended states: not_started → draft_created → doi_reserved → ready_to_publish → publishing → zenodo_published → doi_verified. Store the last error independently of the last successful checkpoint.

| Condition | Recovery |
| --- | --- |
| Metadata validation fails | Show field errors; correct the existing draft. |
| 401 or 403 | Stop; fix credentials, permissions or token scopes. |
| Upload interrupted | Inspect existing files; retry the same intended file. |
| 429 or transient 5xx | Back off; respect Retry-After when present. |
| Publish times out | GET the existing deposition before another action. |
| Create times out with no saved ID | Reconcile account drafts; never blindly recreate. |
| Zenodo succeeds; database fails | Recover the same external result and persist it. |
| Double-click or concurrent worker | Reuse the operation; enforce lock and uniqueness. |
| DOI does not resolve immediately | Retry verification; retain the published record. |

A local idempotency key does not make Zenodo requests idempotent. Maintain a durable operation log and reconcile ambiguous outcomes. Schedule recovery for jobs left in publishing after a crash. Keep tokens out of exception messages and HTTP request logs.

## 13. Corrections and Crossref migration

Published metadata can be corrected without changing the DOI. Treat changes to the scholarly article itself as editorial corrections or versions, with an explicit policy and audit trail. Do not assume the draft API can freely replace a published file; verify the applicable Zenodo file-management workflow before implementing corrections.

[Source: editing published records](https://help.zenodo.org/docs/deposit/manage-records/)

For the future Crossref cutover, keep existing Zenodo identifiers and use Crossref for new articles. Do not automatically mint a second primary DOI for the same existing version. Store the provider on each registration separately from the journal’s default provider. Zenodo and Crossref integrations should implement separate adapters behind your application workflow.

## 14. Sandbox acceptance checklist

- Prepare one accepted test article and verify the saved deposition ID and reserved DOI.

- Generate the PDF with the reservation; confirm the uploaded file matches your stored checksum.

- Publish, retrieve the record, persist the returned fields, and display the result in the admin portal.

- Test metadata errors, missing scopes, interrupted uploads and delayed publication responses.

- Test duplicate clicks, worker restarts and failure after Zenodo succeeds but before the database commits.

- Confirm that no sandbox DOI, access token or private draft link reaches a production public page.

- Switch both base URL and token for production; create a new production deposit rather than copying sandbox identifiers.

## 15. Implementation boundaries

No live Zenodo account was accessed and no record or DOI was created for this guide. Request examples follow the documented deposition API. Validate response schemas, licence vocabulary and account behaviour in the sandbox before rollout. All internal endpoints, database fields, states and recovery rules are proposed JournalSetu implementation decisions.

Retain author permission to deposit the article and apply the selected licence. For independent journals, explicitly agree which account owns and maintains their records. A repository DOI identifies the deposited work; it is not a certification of peer review or journal quality.
