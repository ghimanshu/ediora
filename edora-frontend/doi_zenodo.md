# Register an Article DOI through Zenodo APIs

Implementation reviewed: **3 December 2026**. No live Zenodo deposit or DOI was created during implementation. Provider calls were tested using mocked HTTP responses, including PostgreSQL concurrency and crash recovery.

## Implemented end-to-end workflow

1. **Editor -> Manage articles -> Edit article:** upload the final PDF; save the abstract, publication date, authorised license ID, ordered creators, optional affiliations/ORCIDs, keywords and pages. Confirm deposit permission and consent to the DOI citation sheet. Publish the journal/article and assign an issue under a Published or Archived volume, with an effective issue publication date.
2. Save the article, reopen it and select **Request DOI**. The editor and admins receive unread notifications and queued emails. The editor sees progress and can refresh it; the open screen also refreshes automatically.
3. **Admin -> Management -> DOI Requests:** review the request and source PDF. Admins may also create a request for an eligible saved article.
4. Select **Prepare DOI & PDF**. The durable worker validates the saved article, creates/reuses its Zenodo draft, saves the returned draft/bucket, reserves an inactive DOI, appends a citation sheet to the original manuscript and uploads that exact generated PDF. The original upload and prepared bytes/checksums remain stored separately.
5. Preparation stops at **READY_TO_PUBLISH**. Review **Review prepared PDF**, authors, journal metadata, date, license and reserved DOI. Tick the review acknowledgement. A reservation is **not an active DOI**.
6. Select **Publish article**, then confirm. Approval includes the prepared checksum and source fingerprint. The worker rechecks metadata and remote PDF bytes before publishing this exact version.
7. The worker confirms `submitted=true` and `state=done`, saves the **ZENODO_PUBLISHED** checkpoint, then verifies the returned DOI, public record and deposited PDF through Zenodo APIs. It retains returned identifiers/URLs and does not infer a record ID from the draft ID.
8. Production completion attaches the DOI and prepared PDF to the article, updates public feeds and new ZIP exports, and sends notifications/emails. Sandbox completion never attaches a sandbox DOI to the article. Existing deployment snapshots remain unchanged.

**Recovery:** manual **Check Zenodo status** performs authenticated reads only. Delayed public-record availability, 429 and transient errors use bounded exponential backoff with Retry-After. Failed unpublished drafts can be prepared again with corrected saved metadata, reusing their draft. Ambiguous creation requires an admin to reconcile the existing draft ID. Publication ambiguity is checked against the same record rather than blindly repeating publication.

**Changes after preparation:** an article edit invalidates the prepared version. Prepare and review it again. Active, unresolved and registered records cannot be silently overwritten. Related journal publication/volume changes are blocked while processing.

**Corrections and versions:** admins can expand **Correct published metadata**, enter the reason and approved correction, then update the existing record without changing its DOI or PDF. The prior metadata and approval are audited. For a manuscript change, the editor selects **Create scholarly version** on the registered article, uploads a revised PDF and follows the same review process. The worker uses Zenodo's new-version action and returned latest-draft link. Prior records retain their own DOI and PDF. Provider/agency/version fields and database uniqueness prevent another primary DOI for the same version; a future Crossref adapter must retain existing Zenodo registrations.

### Configuration and verification

The existing `ZENODO_TOKEN` stays in ignored `.env.local` and is loaded only by the backend API/worker. Use a separate sandbox account/token when changing environments. Do not add `NEXT_PUBLIC_` to any provider credential.

```dotenv
ZENODO_ENVIRONMENT=production
ZENODO_POLL_INTERVAL_SECONDS=120
ZENODO_WORKER_TICK_SECONDS=5
ZENODO_HTTP_TIMEOUT_SECONDS=45
ZENODO_MAX_RETRIES=8
ZENODO_MAX_BACKOFF_SECONDS=3600
ZENODO_USER_AGENT=JournalSetuDOI/2.0
ZENODO_VERIFY_RESOLVER=false
```

Set a deployment-specific user agent including your public contact URL/email. `ZENODO_VERIFY_RESOLVER=false` preserves the requested **Zenodo API-only** verification policy; the stored method is `zenodo_api`. Setting it to `true` also checks the production DOI resolver, without sending the account token there, and records `resolver_and_zenodo`. Sandbox identifiers are never resolver-verified as production DOIs. API verification is not a claim that the resolver has already propagated.

Recreate API and worker after configuration changes. Apply migrations through **0027** before starting the updated worker. Schema upgrades pause older unfinished jobs for explicit review. Full contracts and rollout commands are in [ADMIN_API.md](../edora-backend/ADMIN_API.md).

### Live acceptance still required

No sandbox credentials were supplied for a live acceptance run. Before production use, run one authorised sandbox article through prepare, PDF review, publish and verification. Confirm the real account's license vocabulary, token scopes (`deposit:write`, `deposit:actions`), response shapes and file replacement/version behavior. Existing mocked and PostgreSQL tests do not establish live account acceptance. Do not use the production token for disposable tests.

The API details below explain the provider protocol. Where older design guidance differs, the implemented workflow above and backend contract take precedence. Official reference: [Zenodo REST API](https://developers.zenodo.org/).

## 1. Scope and prerequisites

This procedure deposits an authorised article PDF and metadata on Zenodo, publishes the record, and obtains its DOI. It uses the documented **Deposition API** (`/api/deposit/depositions`), not a mixture of that API and differently structured record-draft interfaces.

Zenodo's endpoints are publicly documented; uploading and publishing require authentication. Public availability does not mean anonymous write access. Authorisation to publish must come from the article's rights holder. Check the final PDF, author order, actual publication date, licence and deposit visibility before proceeding.

Use [Zenodo's upload guide](https://help.zenodo.org/docs/deposit/create-new-upload/) alongside this API procedure. Sandbox records are for testing, not production citations.

## 2. Select the environment and create a token

| Environment | Origin |
| --- | --- |
| Test | `https://sandbox.zenodo.org` |
| Production | `https://zenodo.org` |

Create an account in the selected environment. In account Applications, create a personal access token with `deposit:write` and `deposit:actions`. Keep the token server-side. Never put it in browser JavaScript, a journal ZIP, a query string, Git or a notification.

Use these headers for authenticated requests:

```http
Authorization: Bearer <ZENODO_TOKEN>
User-Agent: JournalSetuDOI/1.0 (+https://portal.example.org; admin@example.org)
```

Add `Content-Type: application/json` for JSON bodies. Replace example contact details with the actual administrator's details. Account/token and API reference: [official developer documentation](https://developers.zenodo.org/#authentication).

In the requests below, `<ORIGIN>` means the selected origin; `<ID>` is returned by Zenodo. Do not copy an ID from another environment. Any returned upload URL must match the selected trusted environment before sending a token to it.

## 3. Create one draft

```http
POST <ORIGIN>/api/deposit/depositions
Authorization: Bearer <ZENODO_TOKEN>
User-Agent: JournalSetuDOI/1.0 (+https://portal.example.org; admin@example.org)
Content-Type: application/json

{}
```

Expected: **201**. Save `id`, `links.bucket` and the returned action links. Retain this draft ID against the editor's DOI request **before** continuing. This is our recommended local tracking rule to prevent duplicate deposits.

Source: [create deposition](https://developers.zenodo.org/#create).

## 4. Prepare and submit article metadata

Create a local JSON document for the approved article. This is an illustrative payload, not real article data. Replace `<VALID_LICENSE_ID>` with the appropriate identifier from Zenodo's licence vocabulary (`GET <ORIGIN>/api/vocabularies/licenses`); do not assume the journal's free-text copyright field is a valid API licence identifier.

```json
{
  "metadata": {
    "upload_type": "publication",
    "publication_type": "article",
    "title": "Example: Regional Trade and Economic Growth",
    "creators": [
      {"name": "Sharma, Anika", "affiliation": "Example University"},
      {"name": "Jain, Himanshu", "affiliation": "Example Institute"}
    ],
    "description": "An approved abstract describing this article's research and findings.",
    "publication_date": "2026-12-01",
    "access_right": "open",
    "license": "<VALID_LICENSE_ID>",
    "keywords": ["economics", "trade"],
    "prereserve_doi": true
  }
}
```

```http
PUT <ORIGIN>/api/deposit/depositions/<ID>
Authorization: Bearer <ZENODO_TOKEN>
User-Agent: JournalSetuDOI/1.0 (+https://portal.example.org; admin@example.org)
Content-Type: application/json

<complete JSON document above>
```

Expected: **200**. Review validation errors before continuing. Metadata field definitions: [deposition metadata](https://developers.zenodo.org/#deposition-metadata).

Our metadata preparation checks:

- Use confirmed family/given names and preserve author order; do not guess name components from JournalSetu's existing strings.
- Replace the example date with the article's real publication date.
- Add verified journal title, volume, issue, pages and ISSN using the corresponding documented journal metadata fields where applicable.
- Confirm any optional ORCID belongs to that author; do not supply invented identifiers.
- Use an accurate abstract and the rights holder's approved licence. Open access in the example is a choice, not a mandatory default for every deposit.
- Treat the saved local metadata as a complete authoritative payload for this request; avoid accidentally replacing it with a partial update during retries.

## 5. Optional DOI reservation and existing DOI handling

For a new identifier, the metadata request above asks for reservation. Read the reserved value from `metadata.prereserve_doi.doi`. If needed, include that value in the approved PDF before uploading.

**A reservation is not an active registration.** It becomes registered when the record is published. Deleting the draft loses its reservation. Do not invent a prefix/suffix or replace the returned identifier with an JournalSetu-generated value. [Reservation guidance](https://help.zenodo.org/docs/deposit/describe-records/reserve-doi/)

If the exact article already has a DOI, preserve it by providing `metadata.doi` instead of requesting a second DOI. Do not use a related article's DOI for a separate supporting dataset. This changes the goal from obtaining a new DOI to depositing a record carrying its existing identifier. [Existing DOI instructions](https://help.zenodo.org/docs/deposit/describe-records/reserve-doi/)

## 6. Upload the PDF to the returned bucket

```http
PUT <links.bucket>/article.pdf
Authorization: Bearer <ZENODO_TOKEN>
User-Agent: JournalSetuDOI/1.0 (+https://portal.example.org; admin@example.org)
Content-Type: application/octet-stream

<raw bytes of the approved article.pdf>
```

This is a binary request, not JSON/base64 or the older multipart file endpoint. `<links.bucket>` is the complete returned URL; do not prepend the origin again.

For an HTTP client such as curl, the equivalent file transfer is:

```bash
curl --fail-with-body --silent --show-error \
  --request PUT "$BUCKET_URL/article.pdf" \
  --header "Authorization: Bearer $ZENODO_TOKEN" \
  --header "User-Agent: JournalSetuDOI/1.0 (+https://portal.example.org; admin@example.org)" \
  --header "Content-Type: application/octet-stream" \
  --upload-file ./article.pdf
```

These are documentation examples, not commands executed by this guide. Load secrets securely rather than pasting literal tokens into commands or logs.

Source: [official bucket-upload quickstart](https://developers.zenodo.org/#quickstart-upload).

## 7. Inspect the saved draft

```http
GET <ORIGIN>/api/deposit/depositions/<ID>
Authorization: Bearer <ZENODO_TOKEN>
User-Agent: JournalSetuDOI/1.0 (+https://portal.example.org; admin@example.org)
```

Expected: **200**. Compare the returned `files` and `metadata` against the approved local article snapshot. Check filename, size and available checksum, then review the draft in Zenodo if required.

Our publication checklist: correct article, correct account, complete PDF, correct authors/licence, no duplicate DOI, production environment selected deliberately, and final administrator approval recorded. Do not publish an editor's latest unsaved/unapproved changes by accident.

## 8. Publish the article record

Publication makes the approved deposit public according to its selected access conditions. The administrator should explicitly confirm this action first.

```http
POST <ORIGIN>/api/deposit/depositions/<ID>/actions/publish
Authorization: Bearer <ZENODO_TOKEN>
User-Agent: JournalSetuDOI/1.0 (+https://portal.example.org; admin@example.org)
```

Expected: **202 Accepted**. Inspect the response and repeat the authenticated draft GET to establish the final state. The deposition representation documents `submitted`, `state`, `doi`, `doi_url`, `record_id` and `record_url`. A successful HTTP submission alone is not our completion check. [Publish action and response model](https://developers.zenodo.org/#publish)

## 9. Verify the published article and DOI

1. Confirm the deposition is published (`submitted: true`, completed state) and has the expected files and metadata.
2. Obtain the published record ID/URL and exact DOI from the response; do not reconstruct them from a guessed sequence.
3. Retrieve the public record:

   ```http
   GET <ORIGIN>/api/records/<RECORD_ID>
   ```

4. Confirm title, ordered authors and uploaded PDF match the approved article.
5. In production, open the returned `doi_url` and confirm it resolves to that Zenodo record. Allow propagation time and retry verification if necessary; do not mint another DOI because resolution is delayed.
6. Save the verified result locally only after these checks pass. Treat sandbox outcomes as test outcomes, never as a live DOI for an editor.

Public record lookup: [records API](https://developers.zenodo.org/#records). The DOI identifies the Zenodo record; it does not automatically point to the journal's own subdomain.

## 10. Version choice and later changes

For an exact article version, store its version-specific DOI. Keep the concept DOI separately if needed; it represents the set of versions and resolves to the latest version. [Zenodo DOI versioning](https://zenodo.org/help/versioning)

Journal deployment versions V1/V2 are separate from article versions. A page-layout deployment must not create another article DOI. Later file corrections, metadata edits or withdrawals should follow Zenodo's applicable record-management process; do not start a fresh, unrelated upload as a workaround.

## 11. API failure and recovery checklist

Our proposed handling policy:

| Situation | Action |
| --- | --- |
| Validation error | Read field errors; correct metadata; retain the same draft |
| Authentication/permission error | Verify environment, account ownership and token permissions |
| Conflict or rate limit | Re-read state; respect retry guidance; back off |
| Upload timeout | Inspect the existing draft/file before attempting another transfer |
| Publish timeout | Query the saved deposition ID and public record before retrying |
| Ambiguous create response | Reconcile the account's recent drafts against our request tracking; do not blindly repeat draft creation |
| Unresolved outcome | Keep request in a pending/uncertain state for admin review |

Use bounded retries, sanitised logs and an operator-visible tracking reference. Never assume an arbitrary custom idempotency header is supported. A network failure does not prove that the provider rejected the operation.

## 12. End-to-end process from the editor's perspective

**Proposed dashboard experience, not implemented functionality.** The admin performs the Zenodo operations described above; the editor uses JournalSetu and does not need the admin's Zenodo token or account credentials.

### Step 1: Prepare the article

Sign in to the editor dashboard, open **Manage Articles**, and select an article belonging to your journal. Save the final heading, ordered authors, affiliations where available, abstract, citation information and PDF. Confirm the journal, volume/issue and publication date are correct.

Under the initial eligibility policy proposed in `doi.md`, the journal and article must be Published and the volume must be Published or Archived. The DOI area should explain any missing requirements before allowing a request.

### Step 2: Check for an existing DOI

Check whether this exact article already has a DOI. If it does, provide it for admin verification instead of requesting a duplicate. If the record is a different version or a supporting research object, explain that relationship so the admin can decide the appropriate treatment.

### Step 3: Request Zenodo registration

Open the article's **DOI** area and select **Request DOI**. Review the article summary and choose/request the **Zenodo** route where the publisher permits it. Add an optional note and confirm that the rights holder permits depositing the selected PDF under the proposed licence and visibility.

The confirmation should explain that the DOI will identify a Zenodo-hosted record. Publication there is a separate action from publishing a journal website or requesting a subdomain deployment.

### Step 4: Receive the request acknowledgement

After confirming, receive a request reference, submission timestamp and **Requested** status. The admin receives an email and unread notification identifying your article. You receive an acknowledgement by email and an unread notification in **Dashboard -> Notifications**.

Return to the article to track the same request. Repeated clicks should reopen its details rather than create another active request.

### Step 5: Respond to the admin

When the admin starts checking the article, the status becomes **Under Review**. If it changes to **Needs Information**, read the reason in the article/request details or Notifications, correct the requested information, and select **Resubmit**.

For example, the admin may need author-name clarification, a corrected PDF or permission/licence details. The same request retains the discussion and revised metadata history. A **Rejected** request should show a reason and the permitted route to correction or reopening.

### Step 6: Track registration

After approval, the status becomes **Registering** while the admin's process deposits and publishes the approved article on Zenodo. A reserved DOI may be shown as **Reserved - not yet registered**; do not treat it as the completed public link.

If processing fails or the outcome is uncertain, see **Failed** or **Registration Uncertain** with an actionable explanation. Contact the admin or follow the requested correction; do not start an unrelated upload to bypass the pending request.

If you change the PDF or important metadata during processing, the request must show that the article has changed. The admin should reconfirm the exact version before publication instead of silently using whichever version was last edited.

### Step 7: Receive and use the verified DOI

After successful publication and verification, the request becomes **Registered**. Receive an email and unread notification with a link back to the article. The article should display:

- The verified DOI URL and copy/open actions.
- The Zenodo record link, kept separate from your journal page and PDF links.
- Registration time and the request reference.

Open the DOI to check that it reaches the intended article record. Use the specific article-version DOI in citations. Normal article editing must not let you replace or clear the registered DOI.

### Step 8: Update the journal website when needed

The proposed DOI integration should expose the link in relevant article details, Current/Archives feeds and fresh website exports. Live API-driven pages may pick up the updated article metadata; existing frozen deployment versions remain unchanged. If the published site uses frozen content, request deployment of a new approved journal version.

A website deployment does not create another article DOI. If the deposited article itself needs correction, request admin assistance with the existing Zenodo record/version workflow.

### Example journey

**Manage Articles -> Select article -> Request DOI (Zenodo) -> Requested -> Under Review -> Needs Information, if required -> Resubmit -> Registering -> Registered -> Notification -> Open/copy DOI.**

## 13. JournalSetu backend integration notes (future work only)

The intended call chain is **dashboard -> internal frontend API -> authenticated Python backend/job -> Zenodo**. No direct authenticated browser-to-Zenodo calls should be added.

Keep one local request reference mapped to the environment, authorised account, deposition ID, bucket URL, approved PDF hash, metadata hash, publication state, record ID/URL, version DOI and optional concept DOI. Store the agency as DataCite and service as Zenodo. Protect secrets and validate returned URLs against trusted provider hosts.

On verified success, attach the DOI to the same editor-owned article, complete its DOI request and create an unread notification plus email. Keep journal URL, PDF URL, repository URL and DOI URL separate. These are proposed persistence and UI steps; this documentation does not create fields, migrations, endpoints or jobs.

## Official references

- [Zenodo developer API reference](https://developers.zenodo.org/)
- [Create and publish an upload](https://help.zenodo.org/docs/deposit/create-new-upload/)
- [Reserved and existing DOIs](https://help.zenodo.org/docs/deposit/describe-records/reserve-doi/)
- [DOI versioning](https://zenodo.org/help/versioning)
