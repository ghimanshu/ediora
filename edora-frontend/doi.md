# DOI Registration and Request Workflow

Status: implementation proposal only; application code has not been changed.
Documentation reviewed: 30 November 2026. Zenodo option added: 1 December 2026.

## 1. Intended outcome

Editors request a DOI for an article belonging to their journal. Administrators review the request, register the article with the publisher's DOI registration agency, verify the registration, and return the DOI to the same article. Both parties receive email and unread portal notifications at relevant stages.

Admins must also be able to initiate registration directly for an eligible article without waiting for an editor request. An article's DOI process is independent of journal deployment requests and V1/V2 deployment versions.

This document proposes Crossref as the first provider for journal articles. No membership, prefix, credentials, production domain, or publisher authority is assumed to exist.

## 2. What obtaining a DOI actually means

A locally generated identifier is a **reserved candidate**, not a registered DOI. For direct agency registration, the publisher must have an authorised prefix and deposit the article's metadata with its registration agency. Repository-mediated registration, such as Zenodo below, follows the repository's account and deposit workflow instead. Show the final link as `https://doi.org/<registered-doi>` only after successful registration and verification. Crossref describes this registration model in its [content registration documentation](https://www.crossref.org/documentation/register-maintain-records/).

Crossref's public metadata REST API is for lookup and verification; it is not the API for creating DOI registrations. See [metadata access](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/).

## 2.1. DOI registration agencies (complete official directory)

Verified on **30 November 2026** against the [DOI Foundation's current agency directory](https://www.doi.org/the-community/existing-registration-agencies/). It lists these **12 agencies**:

| Registration agency / official website | Main community or content |
| --- | --- |
| [Airiti DOI](https://www.airiti.com/en/page_doi.html) | Taiwan; Chinese/English scholarly publications |
| [BSI Identify](https://identify.bsigroup.com/) | Construction-product identification |
| [Chinese DOI - ISTIC & Wanfang Data](https://www.chinadoi.cn/) | Chinese research publications and data |
| [China National Knowledge Infrastructure (CNKI)](https://oversea.cnki.net/) | China-based scholarly resources |
| [Crossref](https://www.crossref.org/) | Scholarly publishing |
| [DataCite](https://datacite.org/) | Research data and other research outputs |
| [Entertainment Identifier Registry (EIDR)](https://www.eidr.org/) | Audiovisual content and services |
| [HAND](https://www.handidentity.com/) | Entertainment/sports talent and characters |
| [Japan Link Center (JaLC)](https://japanlinkcenter.org/) | Japanese academic/research content |
| [Korean DOI Center - KISTI](https://www.doi.or.kr/) | Korean research outputs |
| [mEDRA](https://www.medra.org/) | Digital intellectual property/documents |
| [Publications Office of the European Union (OP)](https://op.europa.eu/) | EU institutional publications, data and grants |

These are genuine DOI agencies, but their sector coverage and admission arrangements differ. Listing an agency does not establish that it will accept this publisher or this journal. Confirm eligibility, supported content, charges, deposit tools and maintenance obligations directly before choosing one. Chinese DOI and CNKI are separate directory entries; ISTIC and Wanfang jointly operate Chinese DOI.

### Choosing an agency for this application

**Proposed first integration: Crossref**, following the journal-article workflow documented below. This is an implementation recommendation, not a claim that Crossref is the only valid provider. Evaluate mEDRA and relevant regional services if their onboarding and journal support fit the publisher. DataCite may fit a broader research-output/repository workflow; confirm the intended article use with the provider. Sector-specific agencies should not be offered as interchangeable journal registrars.

The portal should enable only providers with an approved publisher account and a tested adapter. Each adapter needs its own metadata mapping, authentication, deposit/report handling, sandbox and verification process. Changing the provider name in configuration will not make Crossref's XML submission flow work with another agency.

A hosting company, domain registrar, DOI reseller or sponsoring intermediary is not automatically a DOI Registration Agency. If using an intermediary, record the actual underlying agency, prefix ownership, publisher permissions and responsibility for future metadata updates. `doi.org` resolves DOI links; use an agency's registration service to obtain one.

## 2.2. Zenodo: repository-mediated DOI option

**Yes, Zenodo can provide a genuine DOI for an eligible deposited article, not merely a DOI-looking URL.** It is a research repository that registers DOI metadata through **DataCite**, rather than an additional DOI Registration Agency to append to the 12-agency directory. See [Zenodo's DOI principles](https://about.zenodo.org/principles/).

### How it differs from direct publisher registration

| Route | What the admin does | DOI destination |
| --- | --- | --- |
| Direct Crossref publisher registration | Deposits bibliographic metadata under an authorised publisher prefix | Publisher-maintained article landing page |
| Zenodo deposit | Deposits the authorised article file and metadata, then publishes the record | Zenodo's record landing page |

For Zenodo, our platform would link the DOI to its article record while also storing the Zenodo record URL. Do not promise that a Zenodo-issued DOI can instead be configured to resolve directly to the journal's subdomain. Publisher membership/prefix credentials in Section 3 apply to the direct Crossref route, not to an ordinary Zenodo deposit.

### Admin steps for an article without an existing DOI

1. Receive the editor's request and approve the exact article/PDF to deposit. Check the depositor has permission to share that version and select an appropriate licence/access setting. Zenodo requires depositors to hold the necessary rights. [Deposit policies](https://about.zenodo.org/policies/)
2. Sign in to an authorised Zenodo account and create an upload. Test first in [Zenodo Sandbox](https://sandbox.zenodo.org/), keeping production and test records separate.
3. Upload the article PDF. Enter the resource type, title, ordered creators, description, publication date, journal citation details and other required metadata. Include the journal article page as a related link where appropriate.
4. If the article has no DOI, select that option and reserve one if needed for the PDF. A reserved identifier is not yet registered. [Reservation instructions](https://help.zenodo.org/docs/deposit/describe-records/reserve-doi/)
5. Review the files, metadata and visibility; publish the record. Zenodo registers the DOI upon publication. A saved draft alone is insufficient. [Upload and publication guide](https://help.zenodo.org/docs/deposit/create-new-upload/)
6. Verify the published record, article identity and DOI resolution. Return the DOI to the editor's article through the proposed request workflow, recording `provider=zenodo`, `registration_agency=datacite`, the record ID and record URL.
7. Notify the editor by email and unread portal notification. Display the verified DOI in article details, citations and applicable public feeds/exports.

### Existing DOI and version handling

If the same article already has a publisher DOI, enter that existing DOI when depositing it in Zenodo rather than minting another for the same content. Distinct supplementary datasets are separate research objects; do not assign them the article's DOI. [Existing DOI guidance](https://help.zenodo.org/docs/deposit/describe-records/reserve-doi/)

Store a version-specific DOI for the exact article version being cited. Zenodo also supports a concept DOI covering versions; keep it in a separate field if needed. Journal deployment V1/V2 numbers must not create new Zenodo article versions automatically. [Zenodo versioning](https://zenodo.org/help/versioning)

### Proposed application integration

Keep the editor request, admin review, audit and notification flow. Add a provider choice **Crossref / Zenodo** for eligible requests; the selected route must be explicit before publication. The publisher must decide whether repository-hosted DOI records meet its publishing policy.

Implement a separate Zenodo adapter using its supported deposit/upload/publish APIs, with account authorisation, server-only credentials, sandbox testing, durable jobs and retries. Save the draft/record ID before publication so an ambiguous response is reconciled against that record instead of creating another deposit. [Zenodo API documentation](https://developers.zenodo.org/)

Adapt completion checks to the provider: Zenodo/DataCite records must not be rejected simply because Crossref lookup has no result. Verify the record is published, its DOI matches the article and the deposited metadata/files match the approved snapshot. Record both the registration agency and repository service; use separate fields for canonical journal URL, repository URL and DOI URL.

This remains documentation only. Zenodo upload, DOI requests and provider integration have not been implemented in the application.

## 3. Publisher setup: complete before production registration

1. Identify the legal publisher responsible for the journals and confirm permission to register their content.
2. Obtain Crossref membership or an appropriate sponsored arrangement, an assigned prefix, and deposit credentials. Confirm which journals and prefixes those credentials may manage. See [member setup](https://www.crossref.org/documentation/member-setup/).
3. Confirm the publisher's budget and responsibility for membership and registration charges. Use the [current fees](https://www.crossref.org/fees/) rather than hard-coding prices into the portal.
4. Assign an administrator to maintain DOI metadata and destinations long-term. Website moves must not break previously issued identifiers.
5. Obtain a test account from Crossref before integration testing. Keep test and production credentials, endpoints and records separate.
6. Deploy a stable HTTPS production article website. Localhost, authenticated dashboard previews and `file://` pages extracted from a ZIP are not suitable public DOI destinations.
7. Configure a publisher contact address and operational email delivery. Unread notifications must persist even if SMTP fails.

Provider configuration belongs on the backend only. Proposed settings, not existing environment variables:

```dotenv
DOI_PROVIDER=crossref
DOI_REGISTRATION_ENABLED=false
DOI_ENVIRONMENT=test
CROSSREF_PREFIX=<assigned-prefix>
CROSSREF_LOGIN_ID=<authorised-deposit-login>
CROSSREF_LOGIN_PASSWORD=<secret>
CROSSREF_DEPOSITOR_NAME=<publisher-depositor>
CROSSREF_DEPOSITOR_EMAIL=<monitored-address>
DOI_PUBLISHER_NAME=<legal-publisher-name>
DOI_CANONICAL_ORIGIN=https://journals.example.org
```

Use the secrets manager or ignored backend environment file. Never use `NEXT_PUBLIC_*` for deposit credentials. Enable production only after sandbox validation and a deliberate administrator confirmation.

## 4. Article eligibility and metadata preparation

The admin DOI menu can list all articles; eligibility checks determine whether registration can proceed. For this application's initial workflow, require:

- The journal is Published and has a permanent public landing page.
- The article is Published, with a readable PDF or other final full-text access.
- Its assigned volume is Published or Archived, with a valid publication date. An Archived volume remains eligible.
- Complete, approved bibliographic metadata and publisher authority for the journal.
- No previously registered DOI for the same work and no conflicting active request.

These are proposed application rules for published journal articles, not a claim that every agency requires this exact workflow. Submitted and UnPublished articles should display a precise explanation of missing requirements. Preprint and advance-publication registration are outside the first implementation.

| Metadata | Existing source / required work |
| --- | --- |
| Article title, abstract | `JournalArticle.title`, `abstract` |
| Author names | Existing `authors` list; add structured contributor records for deposit-quality names, order, optional affiliations and ORCID; do not guess family names by splitting strings |
| Journal title | `EditorJournal.name`; verify the official registered journal title |
| ISSN/eISSN | `journal_info.eissn`, currently optional free text; validate against publisher records and collect the appropriate print/electronic ISSN |
| Volume, issue | `JournalIssue.volume`, `number` |
| Publication date | Start from `JournalIssue.published_at`; collect and approve article-level online/print dates where relevant |
| Pages or article number | Add dedicated bibliographic fields; do not invent values |
| Publisher, licence, rights | Publisher configuration and journal details; collect an actual licence URL when applicable |
| Article destination | New permanent `canonical_url`, separate from the PDF URL |
| Citation text | Existing `how_to_cite`; preserve editor text and display the DOI separately |
| DOI | New dedicated value; do not overload `article_url`, which already represents access to article content |

Validate the final deposit against the selected, supported Crossref schema. Required fields depend on record structure; the local form must follow the actual journal-article schema rather than treating this table as a substitute.

## 5. Permanent article landing pages

Add a public, article-specific HTML route, for example:

`https://journals.example.org/articles/<immutable-public-article-id>`

This is a proposed URL, not an existing route. It should show article title, ordered authors, journal, volume/issue, publication date, abstract, licence, citation information, DOI when registered, and a PDF view link. Readers must reach the landing page without an editor session.

Use an immutable public ID rather than an editable journal name or slug. Keep redirects and metadata updated if hosting changes. A downloadable website can link to this canonical page without becoming the canonical destination itself. Crossref's [landing-page guidance](https://www.crossref.org/documentation/member-setup/creating-a-landing-page/) explains the requirement for an item-specific page with bibliographic information and full-text access.

After registration, ordinary article unpublish/delete controls must not silently remove the landing page. Require an admin-reviewed preservation, withdrawal or retraction notice where appropriate. Retain the DOI and scholarly record. Journal/editor deletion needs equivalent safeguards; current cascading deletion must be revised for registered articles before rollout.

## 6. Editor dashboard: step by step

1. Open **Manage Articles**, then the article's details/edit screen.
2. Show a DOI area with eligibility, request status and the registered link, if any. Add a compact DOI action in the article list.
3. Select **Request DOI**. Display article, journal, volume, publication details and any missing metadata. The journal is derived from the selected article; editors cannot choose another owner.
4. Ask the editor to review the saved information and add an optional note. Explain that a request does not guarantee registration and that publisher charges may apply.
5. On confirmation, save a Requested record with an immutable metadata snapshot and the article revision/hash. Return a request reference.
6. Send active admins an email and unread notification linking to that particular request. Send the editor an acknowledgement email and unread notification as well.
7. Show progress on the article: Requested, Under Review, Needs Information, Registering, Registration Uncertain, Registered, Rejected, or Failed.
8. For Needs Information, let the editor correct metadata and resubmit the same request with a new snapshot revision. Keep the full history.
9. After completion, show the registered `https://doi.org/...` link and a copy/open action on the article. The editor cannot replace or clear it through normal article editing.

## 7. Admin portal: step by step

1. Add **DOI Requests** to the admin Management menu. Show request reference, article, journal, editor, requested date, status and assigned DOI, with search/status/editor/journal/date filters.
2. For an article with no editor request, provide **Create DOI registration** from an admin article picker. Reuse the same request and audit workflow; notify its editor.
3. Open the request and inspect its metadata, article/PDF, editor note, landing page and prior attempts. Claim it for review so two admins cannot process it simultaneously.
4. Check publisher authority, duplicates, eligibility and landing-page availability. If incomplete, select **Request information** with a reason; if unsuitable, select **Reject** with a reason. Notify the editor by email and unread notification.
5. Choose the authorised prefix. Reserve one opaque, lowercase, random suffix, for example `<assigned-prefix>/q7m2x9k4`. This is illustrative, not an issued DOI. Enforce uniqueness and persist it before contacting the provider. See [DOI construction guidance](https://www.crossref.org/documentation/member-setup/constructing-your-dois/).
6. Preview the complete metadata and destination. Require an explicit confirmation such as: **Register this article DOI with Crossref? This creates a persistent identifier and may incur charges.**
7. Select **Register DOI**. The backend queues a deposit job and returns a tracking reference; the browser must not wait for registration to finish.
8. The worker validates XML and submits it using the provider's deposit interface. Save the batch/submission reference and attempt history. Crossref documents multipart HTTPS deposition at its [XML deposit endpoint](https://www.crossref.org/documentation/register-maintain-records/direct-deposit-xml/https-post/).
9. Track processing and inspect the item-level success/error report. An HTTP success or queue receipt does not mean the article has been registered. Do not invent a polling endpoint: implement and test the reporting interface supported by the publisher's Crossref account.
10. Confirm the provider accepted this exact DOI and metadata; verify that `https://doi.org/<doi>` resolves to the approved article page. Metadata lookup may lag, so retry verification with backoff rather than creating another DOI.
11. Select **Complete / Send DOI to editor**, or let a verified-success job complete automatically. Atomically set the article DOI, mark the request Registered, record the responsible admin and registration time, and queue the completion email/unread notification for the editor.
12. Keep request history visible to admins. The editor sees the result on the same article and in Notifications. Admins receive a completion/failure notification for their processing activity.

### Manual fallback within the same workflow

If automated registration is not enabled, reserve the DOI and export a metadata worksheet or schema-valid XML from the request. The admin can register journal/article metadata with Crossref's [web deposit form](https://www.crossref.org/documentation/register-maintain-records/web-deposit-form/) or upload the generated XML using the supported provider tools. Review the processing log, then return to the portal and use **Verify existing registration**. Record the DOI, deposit reference and evidence before completing the request. Pasting an arbitrary DOI URL must never mark the article Registered without verification.

## 8. States, retries and notifications

| State | Meaning / permitted next action |
| --- | --- |
| Requested | Saved; admin may begin review |
| Under Review | Claimed by admin; approve, request information or reject |
| Needs Information | Editor may revise and resubmit; keep the request reference |
| Registering | Candidate reserved and deposit queued/submitted; reconcile before further submission |
| Registration Uncertain | Timeout or ambiguous provider result; investigate/reconcile the same DOI |
| Failed | Confirmed validation/provider failure; correct metadata and retry safely |
| Registered | Verified DOI attached to article; only audited metadata/destination updates permitted |
| Rejected | Closed with reason; allow explicit reopening after correction |

Prevent multiple active requests for the same article and repeated notifications for the same event. Retries must reuse the reserved DOI. Never allocate V2-style DOI values for deployment versions. A revised publication requiring a distinct DOI is a separate, provider-policy-aware editorial decision.

Use the existing `notifications` system for all DOI emails. Persist notification/outbox events with the status transition; deliver mail asynchronously with retries and a unique event key. Keep provider secrets, verification tokens and raw credential-bearing responses out of notifications. Notify admins on submission/resubmission, and editors on acknowledgement, information requests, rejection, registration completion and actionable failure. Status change pages must remain available even during SMTP outages.

## 9. Frontend implementation map and verification

Proposed frontend changes after this document:

- Extend `src/components/ArticleManager.tsx` and article types with DOI status/link/request actions.
- Add admin DOI request list/detail pages and an entry in `AdminNavigation.tsx`.
- Extend `src/app/api/[...path]/route.ts` with tightly allowlisted internal routes; preserve session and editor-code validation.
- Add the canonical article page and DOI display to `JournalPublicationFeed`, Current/Archives, citations and downloaded website feeds.
- Keep existing deployment snapshots immutable. A newly registered DOI appears in fresh exports/new deployment versions; existing ZIPs only update if their live API-driven content fetches new metadata. Frozen version previews must not be rewritten.

Acceptance checks:

1. An editor can request only their own article; an admin can initiate and review an eligible article across editors.
2. Missing metadata and unpublished content produce clear validation messages without provider calls.
3. Duplicate clicks, concurrent admins and timeouts do not create multiple requests/DOIs/deposits.
4. Failed delivery leaves unread notifications and retryable mail events; event replay does not duplicate them.
5. Only verified registration attaches a DOI; editors cannot forge a registered state.
6. DOI links, public pages and PDFs work anonymously with production URLs; Submitted/private content stays private.
7. Fresh website exports and API feeds expose the DOI; prior saved versions remain unchanged.
8. Delete/unpublish and domain migration preserve registered DOI destinations.
9. Run frontend typecheck/tests/build and backend migration/API/worker tests with a mocked provider. Test the real provider only in its configured sandbox. A production deposit requires publisher approval and may be billable.

## 10. Backend and database implementation plan

All changes below are proposed, not applied. Use the next migration revision available at implementation time.

### Data model

- `journal_articles`: nullable unique normalised `doi`, `doi_registered_at`, stable unique public ID and `canonical_url`. Derive `doi_url` from the stored identifier. Add structured bibliographic/contributor fields as needed; preserve existing article content fields.
- `article_doi_requests`: article/journal/requester/admin IDs, workflow status, notes/reasons, provider, authorised prefix, reserved DOI, metadata snapshot/hash, article revision, timestamps and provider verification evidence. One request lifecycle per article; audited revisions/attempts belong to it.
- `article_doi_attempts`: request ID, unique batch/idempotency key, operation, sanitised payload/report location, result and timestamps. Use the existing candidate for retries.
- Transactional email/provider-job outbox: unique event/job key, request ID, recipient, retry/lease state and scheduling data. Reuse an established queue if one is added before implementation; FastAPI background tasks alone are not a durable registration queue.
- Retain audit records and protect registered articles from destructive cascades. Specify retention and tombstone handling in the migration/service layer.

### Proposed API contracts

Every browser request calls frontend `/api/...` first, which proxies to backend `/api/v1/...`. Only backend workers contact Crossref.

| Method | Backend path | Access / purpose |
| --- | --- | --- |
| GET | `/editor/articles/{id}/doi-request` | Owner's eligibility, request history/status and registered DOI |
| POST | `/editor/articles/{id}/doi-request` | Owner creates request with optional note and expected article revision |
| POST | `/editor/articles/{id}/doi-request/resubmit` | Owner responds to information request with expected request revision |
| GET | `/admin/doi-requests` | Admin filtered, paginated request queue |
| GET | `/admin/doi-requests/{id}` | Admin metadata, evidence and attempt history |
| GET | `/admin/doi-articles` | Admin article search/picker with DOI eligibility |
| POST | `/admin/articles/{id}/doi-request` | Admin-initiated request through the same workflow |
| POST | `/admin/doi-requests/{id}/review` | Claim/review or Needs Information/Rejected with reason |
| POST | `/admin/doi-requests/{id}/register` | Confirm and queue provider deposit; return 202 |
| POST | `/admin/doi-requests/{id}/verify` | Reconcile or verify manual registration, never blindly attach a pasted link |
| POST | `/admin/doi-requests/{id}/complete` | Attach only a provider-verified result, then notify the editor |
| POST | `/admin/doi-requests/{id}/update-metadata` | Audited update of metadata/destination using the same DOI |

Require valid sessions for private GETs. All writes require the existing gateway key, token, matching account editor code, origin validation and role/ownership checks. Derive the journal/editor from the article and never trust ownership IDs in the body. Use request revisions, database constraints/locks and idempotency keys for state transitions; return 409 for stale/duplicate actions.

### Provider adapter, security and release order

Implement `app/doi_service.py`, provider adapter, request schemas/routes, migrations, durable worker and tests. Build XML with a library, escape content, validate against a pinned supported XSD and disable XML external entity/network loading. Use provider endpoints selected from a server-side allowlist and bounded retries; no arbitrary provider URL input.

Validate canonical destinations against approved publisher domains. Protect URL checks against SSRF, including private/reserved addresses, DNS changes and redirects. Limit redirects/timeouts/response sizes. Confirm HTTPS DOI URLs use exactly `doi.org`, contain a plausible identifier and match the intended article and authorised prefix. Syntax or resolver HTTP status alone is insufficient proof.

Implement in this order: publisher setup and domain policy; schema and preservation rules; permanent article pages; request/review UI and notifications; provider sandbox adapter/worker; verification and atomic completion; DOI display in feeds/exports; production readiness review. Update `ADMIN_API.md` when actual contracts are implemented. The initial deliverable is this documentation file only.
