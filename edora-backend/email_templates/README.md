# Email templates

Email formats are provided by JSON files in this folder and database-backed journal templates. Edit JSON files for file-based messages; journal templates can be edited in the admin or journal email settings. New database-backed templates are seeded by migrations and copied to each journal.

## Editing

Each JSON file has three strings: `subject`, `text` (plain-text fallback), and `html` (HTML content). `layout.html` supplies the shared logo/header, card and footer for every HTML email. Keep JSON valid; write newlines inside JSON strings as `\n`. Use `${placeholder_name}` for values. To print a literal dollar sign, use `$$`. Unknown or missing placeholders stop sending rather than sending incomplete content; queued DOI emails retry. Never add line breaks to a subject.

Example: change `doi_registered.json` subject to `Your article DOI is ready: ${article_title}`. Change its HTML to `<p>Your DOI is ready.</p><a href="${doi_url}">Open DOI</a>` (escape the double quotes when entering the JSON string).

Values supplied by users are escaped automatically in HTML. Do not put placeholders inside JavaScript, CSS, event handlers, or raw HTML attributes other than normal text and the supplied URL links. No Python or template expressions are evaluated. SMTP sender, recipients, Reply-To, attachments and recipient permissions are configured in code, not in templates.

## Template inventory and placeholders

| File | Event placeholders |
| --- | --- |
| `contact_request.json` | `${message}`, `${sender_email}`, `${sender_name}` |
| `deployment_received.json` | `${journal_name}`, `${journal_url}`, `${page_count}`, `${version}` |
| `deployment_requested.json` | `${editor_name}`, `${journal_name}`, `${page_count}`, `${review_url}`, `${version}` |
| `doi_corrected.json` | `${article_title}`, `${doi_url}`, `${review_url}` |
| `doi_prepared.json` | `${article_title}`, `${request_id}`, `${reserved_doi}`, `${review_url}` |
| `doi_registered.json` | `${article_title}`, `${doi_url}` |
| `doi_requested.json` | `${article_title}`, `${journal_name}`, `${request_id}`, `${review_url}` |
| `doi_sandbox_completed.json` | `${article_title}`, `${record_url}`, `${review_url}` |
| `legacy_doi.json` | `${body}`, `${subject}` |
| `manuscript_submission.json` | `${abstract}`, `${article_title}`, `${authors}`, `${how_to_cite}`, `${journal_name}`, `${submission_id}`, `${submitter_email}`, `${submitter_name}` |
| `verification.json` | `${verification_minutes}`, `${verification_url}` |
| `journal_published` (database template) | `${journal_name}`, `${member_name}`, `${member_role}`, `${page_count}`, `${publication_details}`, `${version}` |

Every template and the layout also supports `${app_name}`, `${frontend_url}`, and `${year}`. The layout additionally receives `${subject}` (rendered email subject) and `${content}` (rendered HTML). Manuscript authors are a comma-separated string; PDFs remain attached with the visitor's email as Reply-To. DOI URLs and verification URLs are provided by the application; do not replace them with a fixed article or account URL.

`legacy_doi.json` formats pre-existing queued messages whose structured placeholders were not saved. New DOI queue entries retain template identity/context and are rendered when actually delivered, so pending emails use the latest files. The stored outbox subject/body remains an event snapshot. Editor DOI emails remain restricted to production DOI registration; changing a subject does not change this rule. Sandbox and processing messages remain admin-only. When an administrator confirms a deployment as complete, the journal email outbox queues a `journal_published` message for each unique editorial-board email address; repeated confirmations do not queue duplicates.

## Applying changes

Files are read for every email, with no application cache. Docker Compose mounts this folder read-only into both API and DOI worker; editing a file on the host affects the next email without rebuilding. Other deployments must copy/mount this folder beside `app/` in both services. Already sent emails do not change. Adding an unrelated new event requires wiring its template and placeholders in code.

Run `python -m pytest tests/test_email_templates.py -q` from the backend (or through the API container) to check template coverage, rendering, HTML escaping and attachments. Never put real tokens, passwords or recipient data into the template files or test fixtures.


Author workflow templates and placeholders are documented in ../ArticleWorkflow.md. These messages use the editor email as Reply-To. Acceptance sends an attached PDF letter; encrypted profile bank details are decrypted by article-mail-worker at send time. Authors reply with transaction IDs; no payment link is used.


Journal-related messages use `${journal_name}` and `${journal_description}` in the shared email header. Platform messages retain JournalSetu as the header. All messages include a Powered by JournalSetu website link in the footer. Shared layout placeholders are `${email_header_name}` and `${email_header_description}`.

The powered-by footer uses `${platform_website_url}`, configured by PLATFORM_WEBSITE_URL (default https://journalsetu.com), independently of application action links.
