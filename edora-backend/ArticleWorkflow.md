# Article editorial workflow

The editor's New Article form asks only for journal, heading, author contacts (name/email required, affiliation/phone optional), and a Word `.docx` manuscript up to 10 MB. The server assigns the journal's one active volume and the calendar issue for the submission date. The saved status is Submitted. Public submissions use the same lifecycle with CAPTCHA; older downloaded PDF forms remain compatible.

## Stages

- **Submitted:** review the Word file, correct author contacts if necessary, accept or reject.
- **Rejected:** mandatory comments are emailed to all known authors. Authors reply with revisions; upload the new Word file in the same record and Save Article to return to Submitted. History retains the previous document fingerprint.
- **Accepted:** the agreed APC is saved for this article; it defaults to the editor profile and is customizable. The acceptance email includes a professional PDF letter (journal logo/name, title, authors, reference and date), fee, and the editor's bank details. Authors reply to that same email with their transaction ID.
- **Approved:** editor manually verifies the actual payment, records the transaction ID and confirms payment. Every author is queued to receive the 7-day publication confirmation. A zero APC can be approved as WAIVED without a transaction ID.
- **Published:** editor explicitly publishes the approved article with its final PDF. Unpublishing a workflow article returns it to Approved and preserves payment approval.

The DOI & publication tab is available on the edit screen. After approval, save final PDF, abstract and DOI metadata, then Request DOI. The journal and assigned volume/issue must be published/effective. A DOI operation cannot bypass payment approval or expose unpublished articles on the public feed.

## Private API additions

All browser calls go through internal `/api` routes first. Editor requests retain the existing session, editor-code, origin and internal-gateway checks.

- GET `/api/v1/editor/article-submission-context?journal_id=ID`
- POST `/api/v1/editor/articles/submit?journal_id=ID`
- GET `/api/v1/editor/articles/ID/workflow`
- PATCH `/api/v1/editor/articles/ID/manuscript`
- GET `/api/v1/editor/articles/ID/word` and `/acceptance-letter`
- POST `/api/v1/editor/articles/ID/reject` with `comments`
- POST `/api/v1/editor/articles/ID/accept` with `apc_amount`, `apc_currency`, `payment_instructions`, `confirm`
- POST `/api/v1/editor/articles/ID/payment-review` with `approved`, `transaction_id`, optional `note`
- POST `/api/v1/editor/articles/ID/emails/retry` retries failed author emails.

There is no public payment-link endpoint. Email Reply-To is the editor's registered email. Replies are handled in the editor's email inbox and entered manually; the application does not monitor incoming mail or automatically verify bank payments.

## Secure bank details and email delivery

Positive APC acceptance requires bank details in My account. The bank snapshot remains encrypted in the outbox using BANK_ENCRYPTION_KEYS; only the mail worker decrypts it for transmission. Bank values are not put into public journal APIs, logs or plaintext outbox contexts. Keep encryption keys backed up securely and use SMTP TLS in production.

`article-mail-worker` delivers durable author emails with bounded retries. Delivery status and the action history appear in Review & payment. Template files: `article_received.json`, `article_rejected.json`, `article_accepted.json`, `article_payment_verified.json`, `article_payment_revision.json`. Acceptance supports `${bank_details}`, `${apc_amount}`, `${apc_currency}`, `${payment_instructions}`, `${editor_email}` plus article/journal/author placeholders. Templates are read at delivery time. No real emails are sent as part of implementation verification.

Migration 0037 converts older workflow state labels and previous public Submitted records without deleting manuscripts, author data, PDFs, DOI history or saved deployment versions. Historical legacy Published/UnPublished records keep their existing semantics.
