# Super admin and user management

Credentials are in backend `.env`: `SUPER_ADMIN_EMAIL` and `SUPER_ADMIN_PASSWORD`. Never add these to the frontend or NEXT_PUBLIC variables.

After deploying code, run `alembic upgrade head` and `python -m app.seed_admin` from the backend directory. Docker: `docker compose up -d --build api` then `docker compose exec api python -m app.seed_admin`. Provisioning is idempotent: existing admins and passwords remain unchanged; an existing editor is never promoted automatically.

Log in through the normal frontend /login page. Super admins go to /admin; editors go to /dashboard.

Browser -> frontend /api/* -> backend /api/v1/*, including server-rendered account checks. The internal API stores the bearer token in an HttpOnly cookie. The backend enforces roles and active status on every authenticated request.

| Backend endpoint | Method | Purpose |
| --- | --- | --- |
| /api/v1/auth/login | POST | Existing login endpoint, also authenticates admin |
| /api/v1/auth/me | GET | Now includes role and is_active |
| /api/v1/admin/users?offset=0&limit=20&search= | GET | Returns {items, total}; limit 1–100 |
| /api/v1/admin/users/{id} | PATCH | Update first_name, last_name, email, phone, gender, is_active (all required) |
| /api/v1/admin/users/{id} | DELETE | Permanently delete user and their sessions/verification tokens |

All admin endpoints require an authenticated active super_admin. Editor registration cannot set roles. Admin accounts are visible but protected from editing/deletion. Passwords/hashes are never returned. Inactivation revokes sessions and prevents login; reactivation does not restore revoked sessions. Changing email revokes sessions and clears verification; the user must request a new verification email. Duplicate email updates return 409. Missing users return 404. Unauthorized access returns 401/403.

Migration 0002 adds role (default editor) and is_active (default true), preserving existing accounts.


## Website templates

Migration `0003` adds `website_templates` (name, description, validated JSON layout, creation/update timestamps) and `website_template_selections` (one selected template per account). It inserts Classic Journal (horizontal menu) and Sidebar Studio (left menu) once; normal restarts do not overwrite edited layouts.

Migration `0051` adds Cobalt Review (navy and slate, right-hand menu) and Terracotta Editorial (warm ivory and terracotta, horizontal menu) to the admin template library. Existing templates are preserved, and the migration does not overwrite templates with matching names.

| Backend endpoint | Method | Purpose |
| --- | --- | --- |
| /api/v1/admin/templates | GET | List saved templates; super admin only |
| /api/v1/admin/templates | POST | Create template; super admin only; returns 201 |
| /api/v1/admin/templates/{id} | PATCH | Replace editable template fields; super admin only |
| /api/v1/templates | GET | List templates available to authenticated users |
| /api/v1/website/template | GET | Read current account selection, or null |
| /api/v1/website/template | POST | Save current account selection using {"template_id": 1} |

Create/edit body: `name` (1–100 characters), `description` (up to 500), and `layout`. Layout contains `menu_position` (`top`, `left`, or `right`) and an ordered `sections` array with exactly one each of `header`, `menu`, `content`, and `footer`. Every section has `type`, `title` (1–100 characters), and `content` (up to 2000 characters). Menu content uses one item per line. Unexpected fields, invalid placement, duplicate/missing sections, and blank names/titles return 422. Duplicate template names return 409; missing template IDs return 404.

The preview renders plain text, without executing template HTML or scripts. Horizontal layouts follow section order; sidebar menus appear beside the content while other sections span the width. User selections reference live templates, so admin changes also update selected layouts. This provides layout configuration and previews; page publishing and menu destinations are separate features.

Deploy with `docker compose up -d --build api` (startup applies migrations). All frontend requests use matching internal `/api/*` routes, which forward to these backend endpoints.


### Section colors

Every section accepts optional `background_color` and `text_color` fields as six-digit hexadecimal values (for example, `#244c40`). The API normalizes colors to lowercase and rejects invalid values with 422. Omitted/null fields use section-specific defaults, preserving existing template appearances. Colors are stored in the existing layout JSON when a template is saved; no database migration or new endpoint is required. Admin, library, and selected-template responses include resolved colors. Frontend editing provides color pickers, hex inputs, live previews, and per-section color resets.


### Delete a template

`DELETE /api/v1/admin/templates/{id}` requires an active super-admin session. The frontend calls internal `DELETE /api/admin/templates/{id}` after confirmation. Success returns 204 without a body; missing templates return 404. Templates selected by any account cannot be deleted (409); users must first select another template. Template selection and deletion lock the template row to serialize concurrent changes, and database foreign keys also protect references. No migration is required. Starter templates can be deleted when unused and will not be recreated on restart.


## Web pages

Migration `0004` creates `web_pages`: id, title (150 characters), unique slug (150 characters), content_html (TEXT), created_at, and updated_at.

All endpoints require an active super-admin session:

| Backend endpoint | Method | Purpose |
| --- | --- | --- |
| /api/v1/admin/pages | GET | List page summaries without content |
| /api/v1/admin/pages | POST | Create a page (201) |
| /api/v1/admin/pages/{id} | GET | Fetch page HTML for editing/preview |
| /api/v1/admin/pages/{id} | PATCH | Update title, slug, and content_html |
| /api/v1/admin/pages/{id} | DELETE | Permanently delete a page (204) |

Create/edit requires `title`, `slug`, and `content_html`. Slugs use lowercase letters/numbers with single hyphens (example: `about-us`); duplicate slugs return 409. Missing IDs return 404. HTML is limited to 100,000 characters; empty text after sanitization returns 422. `nh3` sanitizes HTML before storage, preserving headings, paragraphs, formatting, lists, code, quotes, and safe links while removing scripts, event handlers, embeds, and unapproved tags/attributes. Pages are managed content records; public routing/publishing is not enabled by this change.

The frontend uses Tiptap's MIT-licensed open-source editor and sandboxed HTML previews. All calls use internal `/api/admin/pages` routes first. The internal proxy allows page bodies up to 650,000 UTF-8 bytes (including JSON escaping); other endpoints retain their 20,000-byte limit. Deploy using `docker compose up -d --build api` to install nh3 and apply migration 0004.


## Journal content seeds (migration 0005)

`0005_seed_journal_pages.py` inserts Home (`home`), About the Journal (`about-the-journal`), Editorial Team (`editorial-team`), and Submissions (`submissions`) into `web_pages`. HTML was rewritten from the corresponding eelet.org.uk pages reviewed on 15 November 2026; source links are included in each page. The migration contains static content and makes no network requests. No API or schema changes are required.

Existing matching slugs are skipped, preserving their title, HTML, and timestamps. Repeated execution is safe. Downgrade intentionally retains all pages to protect editorial changes; it does not remove seed content. Apply with `alembic upgrade head`, or rebuild/start the Docker API. Edit the seeded content under Admin â†’ Pages afterward.

Content decisions: the source homepage conflicts on publication frequency, so no frequency is asserted there. The editorial directory repeats Muhammad Umar Riaz Abbasi; the seed lists him once. No unverified preservation-service implementation or specific Creative Commons license is asserted. Source links point to the original journal, including its submission system; this migration does not implement local manuscript submissions.


## Editor workspace and independent journals

Migration `0006` creates `editor_journals` (owned by an editor, with journal name and complete template name/description/layout copies) and `editor_journal_pages` (independent title/slug/HTML copies, position and timestamps). Journal page slugs are unique within each journal, not globally. These tables reference the owning editor/journal only: no foreign keys or live reads link them to master templates or pages. Deleting an editor removes their journal and copies without affecting other accounts.

| Backend endpoint | Method | Purpose |
| --- | --- | --- |
| /api/v1/editor/profile | PATCH | Update own first_name, last_name, phone, gender, email |
| /api/v1/editor/pages | GET | Read admin page library summaries |
| /api/v1/editor/pages/{id} | GET | Read an admin source page |
| /api/v1/editor/journal | GET | Own journal with copied layout and pages, or null |
| /api/v1/editor/journal | POST | Atomically create private template/page copies |
| /api/v1/editor/journal/template | PATCH | Editors receive 403; only admins can change an existing journal's copied template |
| /api/v1/editor/journal/pages/{id} | PATCH | Edit own copied page using PageInput |
| /api/v1/admin/editor-journals/{id}/template | PATCH | Edit the journal's copied template or apply a selected library template; super admin only |

Editor endpoints require an active verified editor account. No client-supplied owner ID is accepted. Copied-page lookups are scoped to the signed-in editor's journal; other editors' page IDs return 404. Admin accounts cannot use editor mutation endpoints. HTML sanitation and color validation are reused from admin schemas. Editors may select a starter template at journal creation, but only admins can change its template afterward. In the admin journal editor, a super admin can apply any saved library template to the journal. This replaces its copied design and keeps the journal's identity and pages; later library-template changes do not affect it.

Create body: `name` (1â€“150 characters), `template_id`, and distinct `page_ids` (1â€“100). Pages are copied in selection order. Creation locks the editor and source rows, validates all selections, and commits the journal and pages in a single transaction. Missing sources return 404 without partial records; repeat creation returns 409. Admin edits/deletions after creation never update or remove existing journal copies. Copy edits never update masters or other journals. The older `/website/template` selection remains a separate legacy selection and is not a journal; dashboard creation requires explicit selection and confirmation.

Profile email changes revoke sessions, clear verification, and send a new verification link. Duplicate email updates return 409. Role, verification, active status, passwords, and ownership cannot be changed through profile payloads.

Use `docker compose up -d --build api` to apply migration 0006. Frontend uses internal `/api/editor/*` routes only. Editor dashboard Profile is `/dashboard`; Journal is `/dashboard/journal`. The website preview shows saved private content in a sandbox. Public website hosting/publishing, additional journals per editor, and adding pages after initial creation are not implemented by this change.


### Editor-authored pages during journal creation

`POST /api/v1/editor/journal` now accepts optional `new_pages`, an array of `{title, slug, content_html}` validated and sanitized with the same rules as page editing. `page_ids` is optional; include at least one page across both arrays, up to 100 total. Selected admin pages are copied first in selection order, followed by new pages in array order. New pages are written only to the authenticated editor's `editor_journal_pages`, never to `web_pages` or another editor's journal.

Duplicate custom slugs return 422; custom slugs conflicting with selected admin pages return 409. Combined new-page HTML is limited to 1,000,000 characters, with a 100,000-character limit per page. Creation remains atomic; failed validation leaves no partial journal. Frontend internal POST `/api/editor/journal` allows 6,500,000 UTF-8 bytes to accommodate JSON escaping; other existing route limits are unchanged. No migration is required.

The Select pages step allows editors to write, edit, and remove local custom-page drafts with Tiptap. Drafts are persisted when Create my journal succeeds, and can then be edited like other private journal pages. Browser refresh before journal creation discards unsaved drafts.


## Standalone journal preview websites

Migration `0007` adds unique eight-character lowercase alphanumeric `editors.public_code` values and stable `editor_journals.slug` values, including backfills for existing accounts/journals. New accounts receive codes automatically; new journals derive a slug from the name. Non-ASCII-only names fall back to `journal`. The editor code separates journals belonging to different accounts even when their names match.

Editor journal responses now include `editor_code`, `slug`, and `preview_path`. The preview link opens a standalone journal website at `/{editor_code}/{journal_slug}/{page_slug}` (for example, `http://localhost:3000/iut87834/my-journal/home`). Text after a URL port is invalid, so the requested dotted `localhost:3000.code.journal.page` example is represented using valid URL path segments. This does not require DNS or subdomain configuration.

Public read-only endpoint: `GET /api/v1/public/journals/{editor_code}/{journal_slug}`, reached through internal `/api/public/journals/...`. It returns only journal name, slug, code, copied template layout, and copied page titles/slugs/sanitized HTML. It never returns account email, credentials, owner IDs, or edit permissions. Only active, verified editor accounts are available; absent/disabled journals return 404. Preview URLs are shareable and do not require login; the editor code is an identifier, not a password. Edit operations still require the owning editor's session.

The standalone frontend omits portal navigation, renders saved colors and section placement, and creates links for all copied/new pages plus Current and Archives. If the journal already has a page using either slug, that page's content is shown without duplicate menu items. Otherwise those pages show truthful empty states; issue publishing is not implemented. Uppercase page-slug requests redirect to lowercase. Unknown pages return 404. Preview metadata requests search engines not to index the site. Data is fetched without caching so saved changes appear on refresh.

Apply with `docker compose up -d --build api` or `alembic upgrade head`.


## Manage pages after journal creation

- `POST /api/v1/editor/journal/pages`: append a private page using `{title, slug, content_html}`; returns the updated journal with status 201. Reuses HTML sanitization. Duplicate slugs or a 100-page journal return 409. Only `editor_journal_pages` is written; the admin `web_pages` library is never changed.
- `PATCH /api/v1/editor/journal/pages/order`: accept `{page_ids: [3, 1, 2]}` listing every page in the current editor's journal exactly once, in the desired order. Returns the updated journal. Duplicate/invalid IDs return 422; missing or foreign IDs return 409. Changes are atomic and update the existing position column.

Both operations require the owning editor's authenticated session. The journal row is locked to serialize page mutations. Current journal reads, previews, and public website menus use the saved order. No schema migration is needed. Frontend calls only internal `/api/editor/journal/pages` and `/api/editor/journal/pages/order`. Single-page creation uses the same 650,000-byte proxy limit as page editing.


## Multiple journals and tile navigation (migration 0008)

Migration 0008 removes the one-journal-per-editor constraint and adds unique `(editor_id, slug)` plus an owner index. Existing content and preview URLs are preserved. Downgrade refuses when an editor owns multiple journals, without deleting records.

`GET /api/v1/editor/journals` returns the signed-in editor's tile summaries: id, name, slug, template_name, page_count, created_at, updated_at. Full page HTML is not included.

Read and mutation endpoints under `/editor/journal` accept `?journal_id={id}`. Ownership is checked on every request; a foreign journal returns 404. Page IDs must belong to that selected journal even when an editor owns both journals. Legacy calls without a journal ID work for a single journal; multiple journals return 409 requiring explicit selection. Creation permits multiple journals; duplicate name-derived slugs for the same editor return 409. The internal frontend proxy forwards query parameters.

Frontend routes: `/dashboard/journal` lists tiles, `/dashboard/journal/new` creates a journal, and `/dashboard/journal/{id}` opens its management screen. Apply with `alembic upgrade head` or `docker compose up -d --build api`.


## Journal status (migration 0009)

Each journal has `status`, restricted to `Draft`, `Published`, or `NotPublished`. Migration 0009 adds a non-null column with a database default of Draft and a check constraint. Existing journals are backfilled to Draft; newly created journals always start as Draft (creation does not accept status overrides). Tile summaries and full management responses include status.

`PATCH /api/v1/editor/journal/status?journal_id={id}` accepts only `{"status":"Published"}` (or either other allowed value) and returns the updated journal. Only the owning editor can change status; other owners receive 404 and unauthenticated callers receive 401. Invalid status values or unexpected fields return 422. The selected journal is locked and its updated_at timestamp is refreshed. Other journals are untouched.

The frontend uses internal `/api/editor/journal/status?journal_id={id}`, displays badges on tiles and in the workspace, and offers a selector with Save status in Journal Info. Status tracks journal workflow; shareable preview access remains unchanged in every state. Apply with `alembic upgrade head` or rebuild/start the Docker API.


## Admin read-only editor template inspection

`GET /api/v1/admin/editor-journals` lists editor-owned journal template copies with journal name, editor name/email, template name, status, page count, created_at, and updated_at. Supports `editor_id`, inclusive `date_from` / `date_to` creation dates (UTC), `offset` (default 0), and `limit` (default 20, maximum 100). Returns `{items, total}`. Combined filters are applied together. Invalid/inverted date ranges return 422. Includes inactive/unverified editors so administrators can inspect every editor journal.

`GET /api/v1/admin/journal-editors` returns editor ID/name/email choices for editors who have journals. `GET /api/v1/admin/editor-journals/{id}` returns the copied template and saved journal pages with owner identification for read-only inspection. Missing IDs return 404. All three endpoints require an active super-admin session; unauthenticated callers receive 401 and editors receive 403. No mutation methods are provided. Inspection performs no content updates and does not grant access to owner-only editor mutation endpoints.

Frontend: Admin → Editor templates (`/admin/editor-journals`). Open journal launches `/admin/editor-journals/{id}` in a new tab with a view-only template and sandboxed website/page preview. All requests use internal `/api/admin/*` routes; those inspection paths allow GET only. No database migration is needed.


## Admin website ZIP export

`GET /api/v1/admin/editor-journals/{id}/export` requires an active super-admin session and a journal whose status is `Published`. Missing IDs return 404; Draft/NotPublished journals return 409. It returns `application/zip` with an attachment filename and no-store headers. The frontend uses internal GET `/api/admin/editor-journals/{id}/export`, which streams binary data rather than attempting JSON parsing. Other users cannot export through either route.

Admin → Editor → Journal provides **Download Website** next to Open journal. The ZIP contains one journal-named folder with `index.html`, the remaining HTML pages, `assets/styles.css`, and `README.txt`. The homepage is the saved home page or the first ordered page. Filenames are collision-safe, including a page whose slug is index. Menus preserve saved page order, link to relative HTML files, and include Current/Archives once. Existing Current/Archives content is used; missing pages get empty states. Known internal links in page content are rewritten to exported HTML filenames. External references remain external.

Exports use validated template layout/colors and sanitized private page copies. No scripts, Next.js assets, API calls, account credentials, or admin originals are bundled. Supported page HTML excludes images/embeds/forms, so no external asset downloading is performed. Open index.html after extracting the entire folder, or upload the folder contents to a static hosting document root. This is a snapshot; subsequent editor changes need a new download. Generation has a 64 MB uncompressed HTML limit and does not modify journal data. No migration or new package is required.


## Live Current and Archives in exported websites

Migration `0010` adds `journal_issues` and `journal_articles`. An issue belongs to exactly one editor journal; articles belong to issues. Issues store title, volume, number, publication flag and date. Articles store title, author names (JSON list), plain-text abstract, optional HTTP(S) article URL, ordering position and publication flag. These read APIs do not add an issue/article management UI or write endpoints. Empty stores return empty feeds rather than fabricated content.

Backend GET endpoints:

- `/api/v1/public/journals/{editor_code}/{journal_slug}/current`
- `/api/v1/public/journals/{editor_code}/{journal_slug}/archives?offset=0&limit=10`

Both require the exact editor-code/journal-slug pair to resolve to a Published journal owned by an active, verified editor. The code is a public identifier, not a login credential. All returned records are scoped to the resolved journal. Draft/future issues and unpublished articles are omitted. Current is the latest published, dated issue (publication date descending, ID descending for ties). Archives excludes that issue and supports pagination (limit 1–100). Unsafe article URL schemes are returned as null.

Current response: `{editor_code, journal_slug, issue: {id, title, volume, number, published_at, articles: [{id, title, authors, abstract, article_url}]} | null}`. Archives response: `{editor_code, journal_slug, items: [issue], total, offset, limit}`. Unknown/inactive/non-Published journals return 404. Validation errors return 422. No owner email, account data or credentials are exposed.

Frontend public GET endpoints, always forwarding to backend APIs:

- `/api/journal/current?editor_code=ab12cd34&journal_slug=my-journal`
- `/api/journal/archives?editor_code=ab12cd34&journal_slug=my-journal&offset=0&limit=10`

Only these two read-only frontend feeds allow cross-origin access (`Access-Control-Allow-Origin: *`, no credentials). This supports both deployed static subdomains and extracted file:// pages. OPTIONS is supported. Other internal API authentication/origin rules are unchanged. Responses are no-store; backend credentials are never embedded in exports.

New ZIP downloads contain `assets/journal-config.js` and `assets/journal-feed.js`. Current/Archives pages load the feeds via classic JavaScript; regular exported pages remain static. Config includes editor code, journal slug and api_origin derived from backend FRONTEND_URL. Set FRONTEND_URL to the actual frontend HTTPS origin before production export, or edit api_origin in the extracted config. Internet access and a running frontend/backend are required for live feeds. Rendered text uses textContent, article links permit only HTTP(S), and the script validates response journal identity. Archives has Previous/Next controls; failures provide Retry and a configuration/network message. Saved Current/Archives introductory HTML is retained above the live listing.

Re-download existing ZIPs after deploying these changes. Apply migration 0010 using `alembic upgrade head` or the Docker API startup migration. Editor deletion cleans issue/article records before removing journal copies.


## Editor Articles and Volumes (migration 0011)

Editors select a journal at `/dashboard/articles` or `/dashboard/volumes`. Volumes reuse `journal_issues` for compatibility with Current/Archives feeds. Articles now store a direct owning journal, an optional volume (`issue_id`), and a persisted PDF. Migration 0011 backfills article ownership from existing issues without deleting old content. It adds PDF bytes/size metadata, timestamps and a composite foreign key preventing cross-journal volume assignments. A single nullable issue_id permits zero or one volume per article. PDFs are stored as database binary data (deferred from metadata/list reads), so PostgreSQL backups include PDFs and container rebuilds do not lose them. PDF backups and database capacity must be planned accordingly.

All management endpoints require an active verified editor, plus `journal_id` in the query. Every operation verifies ownership and serializes journal mutations with a row lock.

| Backend endpoint | Methods | Purpose |
| --- | --- | --- |
| /api/v1/editor/articles?journal_id=ID | GET, POST | List metadata / create article |
| /api/v1/editor/articles/{id}?journal_id=ID | PATCH, DELETE | Edit or remove article and PDF |
| /api/v1/editor/articles/{id}/pdf?journal_id=ID | GET | Owner PDF download |
| /api/v1/editor/volumes?journal_id=ID | GET, POST | List / create volumes |
| /api/v1/editor/volumes/{id}?journal_id=ID | PATCH, DELETE | Edit volume/membership or delete volume |

Article body: `title`, `authors` (1–50 names, 1–120 characters each), optional `abstract`, `is_published`, and `pdf_base64`. Creation requires a PDF; editing can omit pdf_base64 to retain the old one. Maximum decoded PDF size is 10 MB; base64 decoding, PDF header and EOF markers are checked. This is file-format checking, not a malware scan. The internal JSON proxy permits article bodies up to 15,000,000 bytes. No base64 is returned in article metadata. Published articles require a PDF; legacy articles remain preserved but should be supplied PDFs when edited.

Volume body: `title`, `volume`, optional `number`, `is_published`, optional timezone-aware `published_at`, and `article_ids` in display order. Publishing without a date uses the existing publication date or current time. Selecting articles already assigned elsewhere returns 409; foreign journal article IDs return 404. To move an article, remove it from its old volume first. Removing a volume unassigns its articles while retaining PDFs. Deleting an article removes its membership and PDF.

Public PDF route: `/api/v1/public/journals/{editor_code}/{journal_slug}/articles/{id}/pdf`, reached through frontend `/api/journal/article-pdf?editor_code=CODE&journal_slug=SLUG&article_id=ID`. It requires a Published journal, an active verified owner, a published dated volume and a published article in that journal. Draft/unassigned articles do not have public PDF access. Current/Archives article_url values use this frontend PDF API when an uploaded PDF exists. Browser PDF responses are attachments with no-store and nosniff headers.

All browser requests use internal APIs; management PDFs and public PDFs are forwarded as binary responses. Apply migration 0011 before deploying the new APIs. Downgrade refuses when unassigned articles exist; downgrading removes the newly added PDF columns, so back up the database first.


## All-journal article/volume lists and creation-date filters

`GET /api/v1/editor/articles` and `GET /api/v1/editor/volumes` now default to all records owned by the signed-in editor, across their journals. Both accept optional `journal_id`, `date_from`, and `date_to`; dates are inclusive UTC creation dates, and inverted ranges return 422. An explicitly selected foreign journal returns 404. Ownership is always enforced by joining the journal to the authenticated editor. Responses now include `journal_name` and `created_at`.

Every article and volume still belongs to exactly one journal. Creation requires journal_id; edits, PDF downloads and deletion continue to use each record's existing journal ID. Journal ownership cannot be changed through edit payloads. Volume membership remains restricted to articles in that same journal.

Frontend pages now have All journals/date filters rather than a mandatory journal switcher. Journal selection appears inside new article/volume forms only, and is fixed when editing an existing record. Filters change displayed rows without changing record ownership. Clear restores the all-journal view.

Migration `0012` adds volume creation timestamps for date filtering. Existing volumes are backfilled with migration time because their original creation timestamps were not previously recorded; article creation timestamps are preserved. Apply via `alembic upgrade head` or Docker startup. No other schema/relationship changes are made.

### Archive volumes

Editor volume POST/PATCH bodies and responses include `is_archived` (boolean, default false). Existing ownership and journal scoping apply. Archiving retains article membership and publication state. Current selects the latest published, non-archived volume whose publication time has arrived. Archives includes only explicitly archived volumes; draft and future-dated volumes remain hidden. Public PDFs remain accessible for eligible archived articles. No new endpoint is required. Apply migration `0013` with `alembic upgrade head`.

Volume status: send `status` as exactly `Published`, `UnPublished`, or `Archived` in volume POST/PATCH. Responses include this exclusive status. It takes precedence over legacy flags: Published maps to published/non-archived, UnPublished to neither, Archived to published/archived. Legacy boolean requests remain compatible and cannot persist an unpublished archived state. Article publication remains independent; only published articles appear publicly.

### Journal editorial information

`PATCH /api/v1/editor/journal/info?journal_id=ID` saves that journal's `journal_info`. Frontend calls `/api/editor/journal/info` first. Fields: `editor_in_chief`, `frequency`, `final_decision`, `acceptance_rate`, `plagiarism`, `language`, `review_process`, `open_access`, `copyright`, `eissn`. Each is optional plain text up to 150 characters; omitted fields become empty strings. Returns the updated journal including `journal_info`. Restricted to the owning editor. Migration `0014` adds `editor_journals.journal_info` JSON with an empty default; existing content is preserved.

### Delete a journal

`DELETE /api/v1/editor/journal?journal_id=ID` (frontend `/api/editor/journal?journal_id=ID`) is restricted to its owning editor and returns 204. Deletes journal articles/PDFs, volumes, copied pages, personal template and metadata atomically. Admin library templates/pages and other journals are preserved. No schema migration is needed.

Template journal information panel: `layout.show_journal_info` defaults to true. Classic Journal and Sidebar Studio show a compact right-hand panel beside the page content. Public journal responses include `journal_info`; static ZIPs contain an escaped snapshot of the same values. Blank fields are omitted. Migration `0015` enables the panel on the two starter admin templates without changing their sections or colors. Existing personal layouts use the same default without changing their saved content.

Journal website submissions: public journal data includes `editor_email` for the owner. The right-hand Submissions box links to a mail client addressed to this email, including in fresh ZIP exports. Migration `0016` removes eelet.org/eelet.org.uk hyperlinks and plain URLs from master templates/pages, journal copies and article URLs/abstracts while retaining anchor text. Downgrade does not reintroduce external links.

Admin template editing uses separate Settings/Header/Menu/Content/Footer tabs. Template layouts now accept optional `show_submissions` (boolean or null). A boolean controls the submission panel independently of `show_journal_info`; null/missing retains the prior behavior of following the information-panel setting. Both flags are copied into new journals and respected by previews and ZIP exports. No migration is required for these JSON layout fields.

Journal menu order: migration `0017` adds `editor_journals.menu_order` JSON. PATCH `/editor/journal/pages/order?journal_id=ID` accepts `page_ids` containing each saved page ID plus missing built-in tokens (`current`, `archives`, `submission`) exactly once. Existing numeric-only requests remain compatible. Private/public journal responses include ordered menu slugs; live and exported navigation follow this order. Built-in pages remain read-only. Submission is generated in exports if no submission(s) page was selected.

### Visitor manuscript submissions

Migration `0018` stores single-use, journal-scoped CAPTCHA challenges and private manuscript submissions. For Published journals owned by active verified editors: GET `/api/v1/public/journals/{code}/{slug}/submission/captcha` returns `captcha_id`, an SVG data URL and a ten-minute lifetime. POST `/submission` accepts `full_name`, `email`, `title`, `authors`, `abstract`, `pdf_base64` (PDF up to 10 MB), `captcha_id` and `captcha_answer`. A valid code is single-use; wrong answers consume the code. Limit five submissions per email/journal/hour and 100 live challenges/journal/ten minutes. Returns 201 with a reference. Submitted manuscripts are saved separately from published articles and emailed with a PDF attachment and visitor Reply-To. SMTP failure leaves the saved record with `notification_sent=false` and returns a pending notification message. Frontend and static exports call only `/api/journal/submission` and `/api/journal/submission/captcha`, which proxy to these backend endpoints without session credentials. CORS supports hosted and extracted static sites. Configure SMTP for real editor delivery; local Mailpit captures test emails.

### Submitted articles (current storage)

Migration `0019` backfills existing manuscripts into `journal_articles` and preserves their PDFs, journal ownership, submitter details and notification state. New visitor submissions write only to `journal_articles` with `status=Submitted`, `is_published=false` and no volume. Legacy submission rows remain untouched as a migration backup. Editor article responses include `status` (`Submitted`, `Published`, `UnPublished`), `submitter_name`, `submitter_email`, and `notification_sent`. Article POST/PATCH accepts `status`; it determines `is_published`. Existing boolean clients remain compatible. Manage Articles shows received manuscripts and their submitter details using the existing owner-protected list/edit/PDF APIs; no separate inbox is used. Submitted manuscripts are excluded from public feeds and public PDF endpoints until published.

### Dynamic journal information in ZIP websites

GET `/api/v1/public/journals/{editor_code}/{journal_slug}/info` returns only journal metadata, editor contact and update timestamp for a Published journal with an active verified owner. Frontend `/api/journal/info` provides GET/OPTIONS CORS proxy access; no editor session or credentials are embedded in exports. Every exported HTML page loads `assets/journal-info.js`. It refreshes the journal-info panel and editor email, caching per API origin/editor/journal in localStorage for five minutes. Expired caches refresh; storage restrictions fall back to per-page fetches, network failures retain cached/exported details, and 403/404 responses remove stale cache. No migration is required. Download a fresh ZIP to get the scripts.

### API authorization rules

All backend POST/PATCH/PUT/DELETE requests require the server-only `X-Internal-API-Key`; configure matching `INTERNAL_API_KEY` values in frontend `.env.local` and backend `.env`. Private management writes also require a valid active verified account token and an `X-Editor-Code` (or `editor_code` query) matching that token's owner. Admin mutations retain role enforcement. The internal frontend proxy verifies the HttpOnly session, resolves its code through `/auth/me`, and supplies both headers server-side; Origin is also checked for management writes. Secrets are never placed in downloaded websites. Private GET endpoints still require tokens; editor codes alone cannot protect drafts, submissions or private PDFs. Published website GETs validate editor code, journal slug and publication/active-owner status without a token. Draft preview GETs require the owner/admin session. Login/register/verify/resend/contact remain bootstrap/public mutation exceptions to user-token requirements, but still pass through the internal gateway. Visitor submission remains an explicitly public CAPTCHA-protected POST through the website proxy (also for downloaded sites), with no editor token. No migration is required.

Article create/edit supports optional `volume_id` (strict positive integer or null). Omission preserves current membership on edit; null unassigns; an ID assigns or moves the article to that volume, restricted to the same owning journal. Moving removes it from the former volume and appends it to the destination article order, in the existing journal-locked transaction. Existing editor token/code/gateway checks still apply. No migration is required.

Article citation: migration `0020` adds `journal_articles.how_to_cite` as optional plain text (up to 2,000 characters, default empty). Article create/edit and visitor submission accept `how_to_cite`. Omitting it in article edits preserves existing text; sending an empty string clears it. Private article responses and public Current/Archives feeds return the field. Editor article screens, visitor submission forms, editor notification emails, and live/exported publication lists display it. Public citation text is shown only with published articles and rendered as text, not HTML. Download a fresh ZIP for updated citation rendering and submission forms.

Template Downloads panel: `layout.show_downloads` (boolean, default true) independently enables Copyright Form and Sample Manuscript links. Admin and editor template Content tabs can toggle it. Live website links use frontend `/downloads/copyright-form.pdf` and `/downloads/Sample-Manuscript.pdf` (the actual public filenames). Backend export assets in `app/static/downloads` mirror these PDFs and are bundled into ZIP `downloads/` with relative download links for offline use. Keep those bundled copies synchronized when replacing frontend public files. No migration required for this JSON layout option.

### Journal page lifecycle

Migration `0021` adds `source_type` (`admin`/`editor`) and `is_active` to editor page copies. For legacy pages, matching current admin slugs are conservatively classified as admin copies; unmatched pages as editor-created. New copies record their origin explicitly. DELETE `/api/v1/editor/journal/pages/{id}?journal_id=ID` removes only editor-created pages and returns the updated journal. PATCH `/journal/pages/{id}/status?journal_id=ID` with `{is_active: boolean}` activates/deactivates only admin copies. Owner/token/code/gateway protections apply; admin master pages and other journals are untouched. Private responses include every page with its source/status; public responses exclude inactive pages and include `inactive_page_slugs` so built-in fallback routes cannot recreate them. ZIP exports omit inactive content and navigation. Fresh exports are required to remove pages from previously downloaded websites.

### Add a newly available admin page to an existing journal
`POST /api/v1/editor/journal/pages/library/{page_id}?journal_id={journal_id}` copies the admin page into the authenticated editor's journal and activates it. Uses the normal internal gateway key, session token and matching editor code. A repeated call reactivates the existing admin copy without overwriting personal edits. Slug conflicts with editor-created pages return 409; missing sources return 404. The frontend discovers available sources with the existing editor page library GET endpoint. No migration is required.

## Deployment requests and saved versions
Migration `0023` adds `journal_deployments` with a unique version number per journal, immutable journal JSON, a frozen website archive, live page count and request timestamp. Version creation locks the owned journal before allocating V1/V2/etc.

- `GET /api/v1/editor/journal/deployments?journal_id=N`: own journal request history.
- `POST /api/v1/editor/journal/deployments?journal_id=N`: requires Published status, token, matching editor code and internal gateway key. Body: `{ "expected_updated_at": "<journal.updated_at>", "expected_page_count": 7 }`. Stale confirmation returns 409. Success returns 201 and the saved version summary.
- `GET /api/v1/admin/editor-journals/N/deployments`: admin-only version history.
- `GET /api/v1/admin/deployments/N/site/{file}`: admin-only immutable HTML/CSS/PDF preview. All browser traffic passes through matching internal `/api` routes.

Snapshots include active pages and generated system pages, template settings, journal information, published Current/Archives articles and their PDFs. Preview scripts and submission forms are disabled so versions never fetch later journal changes. Requests appear as persistent notifications/counts in Editor Journals; active super admins also receive email alerts in a background task. Mail failures are logged without discarding requests. Requesting deployment does not configure hosting or publish a subdomain. Deleting a journal also removes its deployment history.

## Account notifications
Migration `0024` adds `notifications`, owned by an editor/admin account with unread status, subject, plain-text body, safe internal detail link and creation time. Notifications are saved in the event transaction before SMTP delivery, and remain available when email fails. Existing historical emails are not backfilled. Verification notifications intentionally exclude secret verification tokens.

Current coverage: registration/resend/email-change verification, contact requests (active admins and a configured contact recipient with an account), manuscript submissions (journal editor), deployment requests (active admins), and deployment request acknowledgements (editor, with matching email). New email-producing flows should call `notifications.notify` in the originating transaction, or `notify_admins` for admin broadcasts, before attempting mail delivery.

- `GET /api/v1/notifications?unread_only=false&offset=0&limit=20`: authenticated account inbox, filtered total and unread count; limit 1�100.
- `PATCH /api/v1/notifications/{id}` with `{ "is_read": true }` or false: change only the signed-in account's notification; another account's ID returns 404.
- `PATCH /api/v1/notifications/read-all`: mark the account's notifications read, returning 204.

Both portals call internal `/api/notifications` routes. Writes require the normal session token, matching editor code and gateway key. No public read access or browser-to-backend requests are added. Menu unread counts refresh every 30 seconds, on navigation, visibility changes and read-status changes.

## Zenodo DOI registration (migrations 0025-0027)

Browser requests always use frontend `/api`; its authenticated proxy forwards to backend `/api/v1`. Admin writes require the admin session, matching account editor code and internal gateway key. Provider credentials never reach the browser. Public article feeds expose only production publication fields.

### Editor and admin workflow

- `GET|POST /editor/articles/{id}/doi-request`: owner-only status/request. Editors fill ordered creators matching the article authors, license, consent, abstract, date, final PDF and publication/volume prerequisites first. Duplicate requests return 409.
- `POST /editor/articles/{id}/new-version`: creates one unpublished successor with no PDF, no DOI and renewed permission required. Upload the revised manuscript and publish it before requesting registration. Prior article/registration remains unchanged.
- `GET /admin/doi-articles?search=&offset=0&limit=30`: eligible-article picker; `POST /admin/doi-articles/{id}/request` creates a request.
- `GET /admin/doi-requests?status=&offset=0&limit=30`: admin queue, checkpoints, metadata, sanitized provider response, complete operation history and preparation/approval/verification audit. Technical diagnostics are admin-only.
- `POST /admin/doi-requests/{id}/prepare` with `{"confirm_publish":true}`: **preparation only**. The legacy `/initiate` alias now has the same preparation-only behavior. Refreshes the saved snapshot and reuses a known unpublished draft. Stops at READY_TO_PUBLISH.
- `GET /admin/doi-requests/{id}/pdf`: stored prepared PDF (source PDF before preparation); `?source=true` explicitly returns the original upload. Admin-only, inline, no-store.
- `POST /admin/doi-requests/{id}/publish` with `{"confirm_publish":true,"prepared_sha256":"<64 hex>","source_fingerprint":"<64 hex>"}`: separately approve the exact reviewed version. Wrong hashes, changed publication metadata or absent preparation return 409. The worker verifies local/remote checksums before the publication POST.
- `POST /admin/doi-requests/{id}/check`: queued provider GETs only; never create/upload/publish. A running lease returns 409. Reverification preserves an existing completed DOI.
- `POST /admin/doi-requests/{id}/retry`: retry failed work without losing lifetime attempt/history information. Refreshes prepublication content; verification failures retain the published record and resume verification. Correcting a failed article invalidates it; use prepare again.
- `POST /admin/doi-requests/{id}/reconcile` with `{"deposition_id":123}`: recover an existing draft after ambiguity; tracking marker, metadata, file and provider-host checks guard subsequent operations. Never blindly retry unknown draft creation.
- `POST /admin/doi-requests/{id}/correct`: admin-approved metadata correction on a verified record. Body: `confirm_publish`, `title`, `abstract`, `metadata` (existing article DOI metadata schema), and a 10-1000 character `reason`. Uses edit/update/publish and verifies the same DOI/file; prior and proposed metadata plus actor/reason remain audited. Manuscript changes use the explicit new-version flow.

Prefixes above are relative to `/api/v1`. Creation responses are 201, queued operations 202. Errors include 401/403 authorization, 409 conflicts/leases and 422 invalid publication data. The internal frontend proxy allowlists each operation and never forwards the Zenodo token.

### Persistence, stages and recovery

`article_doi_requests` retains original and prepared PDFs, SHA-256 values, provider/agency/environment/article version, source fingerprint, DOI reservation, returned published identities/URLs, file details, sanitized JSONB audit data, preparation/publication actors and timestamps, last successful checkpoint, lifetime attempts, consecutive failures, next check and fenced expiring lease. Unique version/environment constraints prevent duplicate primary registrations across providers. No database transaction spans a provider request. Each provider call renews/checks its lease and durable intent precedes non-idempotent actions.

`REQUESTED -> QUEUED -> CREATING -> CREATED -> DOI_RESERVED -> UPLOADING -> READY_TO_PUBLISH` pauses for admin review. Approval continues `PUBLISH_QUEUED -> PUBLISHING -> VERIFYING -> ZENODO_PUBLISHED -> REGISTERED` (or SANDBOX_COMPLETE). FAILED and UNCERTAIN preserve the checkpoint. INVALIDATED requires fresh preparation. Corrections have separate queued/editing/metadata/publishing/verifying stages. A version uses the provider's newversion action and exact returned latest-draft URL instead of a second unrelated deposit.

429/5xx/network/propagation failures use bounded exponential backoff and Retry-After. Create ambiguity requires reconciliation; publish ambiguity resumes authenticated reads. Public-record 404 after confirmed publication is transient until the retry bound. `submitted=true` with `state=error` cannot complete. Source/prepared checksum mismatch stops publication. Token scopes and license errors retain sanitized provider field diagnostics.

`doi_email_outbox` provides at-least-once DOI email delivery with retry; every queued DOI email has a corresponding unread notification. Worker retries SMTP independently of DOI registration. Duplicate email delivery is possible after an SMTP success followed by a local acknowledgement failure.

### Configuration and rollout

Compose loads backend `.env` and ignored frontend `.env.local` on API/worker only. Retain the existing private ZENODO_TOKEN. Production secrets should be injected by the deployment secret manager.

```dotenv
ZENODO_TOKEN=<private-token>
ZENODO_ENVIRONMENT=production
ZENODO_POLL_INTERVAL_SECONDS=120
ZENODO_WORKER_TICK_SECONDS=5
ZENODO_HTTP_TIMEOUT_SECONDS=45
ZENODO_MAX_RETRIES=8
ZENODO_MAX_BACKOFF_SECONDS=3600
ZENODO_USER_AGENT=JournalSetuDOI/2.0
ZENODO_VERIFY_RESOLVER=false
```

Environment selects a fixed HTTPS provider origin; arbitrary hosts, credential-bearing queries and redirects are rejected. Use a different sandbox account/token for sandbox mode. API verification is the default (`verification_method=zenodo_api`), respecting the requested Zenodo-only policy. Optional production resolver verification records `resolver_and_zenodo`; it sends no bearer token to doi.org and verifies the returned target host. Sandbox results never attach a production DOI.

```powershell
docker compose stop doi-worker
docker compose build api doi-worker
docker compose run --rm --no-deps api alembic upgrade head
docker compose up -d api doi-worker
```

Migrations 0026/0027 extend existing data without deleting research records. Older unfinished operations are marked INVALIDATED for explicit review before continuing. Recreate services after environment changes. Starting the worker alone never registers a DOI without a queued, admin-approved operation.

### Verification

Automated tests mock provider responses and cover prepare/review/publish, checksum/metadata changes, authorization, error states, delayed verification, throttling, same-record corrections and linked versions. Opt-in PostgreSQL tests use disposable randomly named databases for concurrent workers and a commit failure after provider publication. They never clean the application database.

```powershell
docker compose run --rm --no-deps api python -m pytest -q
docker compose run --rm --no-deps -e DOI_TEST_POSTGRES_URL=postgresql://journalsetu:journalsetu@db:5432/postgres api python -m pytest tests/test_zenodo_postgres.py -q
```

No live account has been validated by these tests. Perform an authorised sandbox acceptance before production publishing. See frontend `doi_zenodo.md` for operator steps and the [official provider reference](https://developers.zenodo.org/) for scopes and API semantics.


### Article Zenodo activity traces (migration 0028)

`GET /api/v1/admin/doi-requests/{id}/activities?offset=0&limit=20` returns the article's persistent activity log across its DOI requests/environments. Limit is 1-100. Only super admins can read this route; frontend access uses `/api/admin/doi-requests/{id}/activities`. The request workspace's Activity & audit tab displays and refreshes paginated entries.

The `doi_activities` table records admin actions and actor IDs, status changes, worker interruptions, and HTTP start/response pairs with correlation IDs, stage, attempt, host, method/path, sanitized metadata, HTTP status, duration, relevant response headers and response body. PDF operations store byte counts/checksums rather than binary content. Network failures have a request trace plus a failure response. Tokens, credentials, cookies, lease identifiers and query URLs are excluded. No edit/delete API is provided for audit records. Access is admin-only because article metadata and provider diagnostics can be sensitive.

Migration 0028 imports historical stage/method/status events. Earlier full HTTP bodies/timing that were not stored cannot be reconstructed. Future response bodies are retained per operation instead of overwriting the only copy.

A 403 during `POST /api/deposit/depositions` means draft creation was denied before any draft ID was returned. Check a token from the matching Zenodo environment, `deposit:write` for creation and `deposit:actions` for publication, verified account state and any account restrictions. Do not blindly retry or claim that a particular scope is missing solely from the generic provider response.


### DOI request page navigation

Admin DOI Requests opens the paginated queue at `/admin/doi-requests`, with request numbers linking to `/admin/doi-requests/{id}`. The top-right New request link opens `/admin/doi-requests/new`; successful creation redirects to its workspace. Connection is no longer a navigation tab. Workspace section tabs retain review, metadata, corrections and audit/history access.

`GET /api/v1/admin/doi-requests/{id}` returns the individual request plus `current_environment` and `configured` for workspace controls. It is admin-only, returns 404 for unknown requests, and remains readable during active worker leases. The frontend calls it through `/api/admin/doi-requests/{id}`; direct page refresh does not rely on the queue page or its filters.


### Editor publication management updates

- `GET /api/v1/editor/articles/{id}` and `GET /api/v1/editor/volumes/{id}` return owner-scoped details for the standalone edit pages. Unknown or other-editor records return 404.
- `PATCH /api/v1/editor/articles/{id}/status` accepts only `{"status":"Published"}` or `{"status":"UnPublished"}`. The authenticated internal gateway binds the editor code; ownership is enforced. Publishing requires a PDF. Completed DOI identity/PDF bytes are preserved when changing local visibility; active/unresolved DOI work blocks status changes. Changing a prepared article's publication state invalidates preparation and requires fresh review.
- Article list/detail responses include human-readable `doi_status` alongside the existing production `doi_url`. Existing registered DOI links remain available even if the current test environment differs.
- Editor DOI emails are limited to successful production registration (`DOI registered`). Requests, preparation reviews, sandbox completion and metadata-correction workflow emails go to admins. In-app status notifications remain available to editors. Previously queued non-registration DOI emails for editors are cancelled before delivery. Account verification and other non-DOI email flows are unchanged.

Frontend pages: `/dashboard/articles/{id}/edit`, `/dashboard/volumes/new`, `/dashboard/volumes/{id}/edit`. Volume editors use Basic Info and Articles tabs with journal-scoped selection. All reads/writes continue through frontend internal `/api` routes. No database migration is needed for these changes.


## Journal / Volume / Issue / Article hierarchy (migration 0029)

Canonical relationships are `editor_journals -> journal_volumes -> journal_issues -> journal_articles`. A journal has multiple volumes, a volume multiple issues, and an issue multiple articles. Draft articles may remain unassigned; published feeds and DOI requests require an eligible issue and its volume. Composite foreign keys prevent cross-journal issue/article assignment.

### Admin and editor screens

Both portals provide list-first **Volumes**, **Issues** and **Articles** menus. Each list has a New action and dedicated `/new` and `/{id}/edit` pages. Article titles and publication rows link to edit pages. Lists filter by journal, status, creation date and search; Issues additionally filter by volume, and Articles by volume and issue. Admin journal choices include the owning editor's email.

Volume forms manage volume details and show child issues. Issue forms use Basic Info and Articles tabs; only articles in the same journal can be selected, and articles assigned to another issue are unavailable. Article forms select a journal, volume and explicit issue. Each article remains linked to one issue at a time. DOI preparation/registration protections continue to apply.

### API

For either `/api/v1/editor` (owner-only) or `/api/v1/admin` (super-admin):

- `GET /publication-journals`: accessible journal choices.
- `GET|POST /volumes`, `GET|PATCH|DELETE /volumes/{id}`: true parent volumes. Create/update fields: `title`, `volume`, `status` (Published/UnPublished/Archived), optional `published_at`. Writes take `?journal_id=...`. Responses include `issue_ids`, `issue_count`, `article_count`.
- `GET|POST /issues`, `GET|PATCH|DELETE /issues/{id}`: issue fields `title`, `number`, `volume_id`, `status`, optional `published_at`, `article_ids`. Writes take `?journal_id=...`. An existing issue's parent volume cannot be changed silently.
- `GET|POST /articles`, `GET|PATCH|DELETE /articles/{id}`, `GET /articles/{id}/pdf`, `PATCH /articles/{id}/status`: shared article behavior, now with canonical `issue_id`. Read responses include `issue_id`, `issue_title`, `issue_number` and derived `volume_id`/`volume_title`.
- List filters: `journal_id`, `date_from`, `date_to`, `status`, `search`; issue lists accept `volume_id`; article lists accept `volume_id`, `issue_id`. Article UI search also matches author/journal names locally.

All frontend requests go through the internal `/api` proxy. Writes retain session, editor-code and gateway-key validation. Admin access never grants an editor permission to read another editor's records.

### Compatibility and preservation

Migration 0029 retains every existing issue and article ID. Previous volume-shaped records become issues under parent volumes grouped by journal and existing volume number. PDFs, DOI registrations, metadata snapshots, deployment ZIPs, notifications and existing article-to-issue links are preserved. Missing legacy volume numbers are not fabricated. Parent visibility aggregates the migrated issues; issue publication state is retained.

For older API clients, volume payloads containing legacy `number`/`article_ids` fields can still manage a single compatibility issue. A legacy article `volume_id` assignment resolves only an unambiguous issue (or creates the compatibility issue if none exists); multi-issue volumes require explicit `issue_id`. New screens never use direct volume article assignment.

A volume containing issues cannot be deleted. Delete eligible issues first; ordinary article records become unassigned and their PDFs remain available. Issues/articles with DOI history are protected. Volume/issue changes invalidate pending DOI preparation, while active DOI processing blocks conflicting edits. Registered DOI snapshots are not rewritten by the migration.

Public Current/Archives and downloadable websites remain API-driven. The latest effective published issue is Current; archived issues or issues under archived volumes appear in Archives. Unpublished/future volumes or issues remain hidden. DOI metadata uses the parent volume number and selected issue number. Frozen deployment snapshots remain unchanged.

### Rollout

Back up PostgreSQL first, stop the DOI worker, build API/worker, apply `alembic upgrade head`, then restart services. Migration 0029 is transactional in PostgreSQL. Downgrade refuses to flatten a volume with multiple issues; restore the pre-upgrade backup or reconcile data explicitly instead of dropping publications.


### Publication switches

List screens use authenticated status-only updates through the frontend internal API:

- `PATCH /api/v1/{editor|admin}/volumes/{id}/status`
- `PATCH /api/v1/{editor|admin}/issues/{id}/status`

Body: `{"status":"Published"}` or `{"status":"UnPublished"}`. Responses contain the complete updated volume or issue. Switching an archived entity off preserves its archive flag, so switching back on restores Archives. Article assignments and PDF/DOI data are unchanged. Ownership, admin authorization, and active DOI processing guards apply; unpublished DOI preparations are invalidated for review when hierarchy visibility changes.

Admins can change journal publication from the journal list using `PATCH /api/v1/admin/editor-journals/{id}/status`, with `{"status":"Published"}` or `{"status":"NotPublished"}`. The response contains `id`, `status`, and `updated_at`. Editor journal switches use the existing `/api/v1/editor/journal/status?journal_id={id}` endpoint. No database migration is needed for these switches.


### Downloaded journal article navigation

The ZIP includes a non-menu article detail HTML page (normally `article.html?article_id=123`; filename conflicts are resolved automatically). JavaScript calls the frontend GET routes `/api/journal/current`, `/api/journal/archive-tree`, and `/api/journal/article`, always with `editor_code` and `journal_slug`; article detail additionally requires `article_id`.

These proxy to `/api/v1/public/journals/{editor_code}/{journal_slug}/current`, `/archive-tree`, and `/articles/{article_id}`. The tree groups archived issues under their parent volumes without splitting volumes across pagination. Article data includes `pages` from `doi_metadata.journal_pages`. Detail returns `{editor_code,journal_slug,article,issue}` with author names, abstract, citation, PDF/DOI links and volume/issue metadata. Current selects the latest eligible published issue in the latest eligible published volume. Public endpoints require an active verified editor, a Published journal and published, non-future parent volume/issue; hidden articles return 404. Existing flat `/archives` pagination remains available. No database migration is required.


### Deployment request completion

Deployment requests start as `Requested`. Editor and admin deployment-history responses now include persisted `status`, nullable `deployed_at`, and optional `live_url`. After manually deploying the saved version, an admin calls `PATCH /api/v1/admin/deployments/{id}/status` with `{"status":"Deployed","live_url":"https://journal.example.com"}` (`live_url` is optional). The frontend forwards through its authenticated internal API. Completion records the admin and time, creates an unread notification for the journal owner, and queues a `journal_published` email for each unique editorial-board address in the same transaction. Repeated completion calls return the existing result without duplicate notifications or emails. Snapshots and version numbers remain unchanged; this endpoint records completion and does not provision hosting. Migration `0030` backfills existing requests as Requested and adds completion audit columns; migration `0049` seeds the board email template.


### Central email templates

Email formats are provided by `email_templates/` JSON files and database-backed templates. See `email_templates/README.md` for event coverage and placeholders. Rendering escapes user values in HTML and rejects invalid subjects. DOI outbox entries persist template name/context (migration `0031`), then render the latest files when sent; legacy entries use `legacy_doi.json`. Journal emails use the database-backed template and journal-specific template copy. Editor DOI recipient restrictions use the event key rather than the editable subject. Compose mounts the JSON template folder read-only into both API and worker, allowing host edits without rebuilding. No new API endpoint is needed.


### Mandatory journal publishing information

Save journal details through the existing `PATCH /api/v1/editor/journal/info?journal_id={id}` endpoint. Draft and NotPublished journals can retain incomplete publishing details. Before setting `Published` (editor or admin) or requesting deployment, the journal must contain:

- `journal_level`: `National` or `International`.
- `editorial_board`: at least one `{role,name,email,phone}` object. Name and valid email are mandatory; phone defaults to empty. Roles: `Editor-in-Chief`, `Managing Editor`, `Associate Editor`, `Editorial Board Member`.
- `frequency`: `Monthly`, `Quarterly`, `Biannually` (twice yearly), or `Annually`.
- `languages`: one or more distinct language names, e.g. `["English","Hindi"]`.
- `review_process`: `Single Blind` or `Double Blind`.
- `access`: `Open`, `Gold`, or `Premium`.
- Nonempty `copyright`.

Missing requirements return HTTP 422 with a readable list and do not change the journal status. Editing a published journal must keep these requirements complete. Existing published journals are not automatically unpublished; they must complete details before a new publication/deployment action. Legacy `language`, `open_access`, and `editor_in_chief` display strings remain supported and are synchronized with structured information; known legacy frequency and review labels are normalized. Public journal APIs expose board names/roles while excluding board email/phone. The preview and ZIP sidebar retain compact single-line fields for level, languages and access. Fields live in the existing journal JSON column, so no schema migration is needed.


### Editor Board and journal-level lock (0032)

Each member includes `first_name`, `last_name`, `official_email`, `institution`, `country`, and `role`; optional `phone` remains supported. Legacy `name` and `email` are synchronized aliases so old records can be completed without inventing identity data. Country values are normalized to ISO region codes (e.g. IN, GB); the UI shows country names. International journals must contain members from at least two distinct countries. There is no fixed member-count limit.

`editorial_locked_at` records the first publication time and cannot be reset through any API. After publication, existing board members cannot be edited, removed, or reordered; editors may append new members through the journal-info API, including after unpublishing. Attempts to alter the saved members return HTTP 409. The `journal_level` also remains locked and changing it returns HTTP 409. Published journals must retain a complete board and satisfy the international-country requirement; invalid updates return HTTP 422. Legacy published journals must complete the required details once. Do not fabricate missing first/last names, institutions or countries in migration data.

Saving members automatically creates an Editor Board page if none exists, or updates the existing Editorial Team page in place while retaining its URL. The page is generated from journal data, always active and cannot be edited/deleted/deactivated through page APIs. Names, roles, official email, institution and country appear in previews and exported HTML. Phone numbers remain private. Exported pages refresh board data through the existing cached journal-info GET API. Migration 0032 adds the persistent lock and renames Editorial Team page titles to Editor Board; it retains page URLs and original content records until the generated view replaces them.


### Scheduled announcements (0033)

Editors manage their own journals; admins manage announcements for any editor's journal. Authenticated CRUD routes are `/api/v1/{editor|admin}/announcements` (GET/POST) and `/announcements/{id}` (GET/PATCH/DELETE). Input: `{journal_id,title,start_date,end_date,content_html}`. Dates are required ISO dates; end must not precede start. Rich HTML is sanitized with the existing page allowlist. Journal assignment cannot change after creation. List filters include `journal_id`, `editor_id`, `status` (Active/Scheduled/Expired), and `search`. Writes require the normal session/editor-code/internal-gateway checks.

Public `GET /api/v1/public/journals/{editor_code}/{journal_slug}/announcements`, proxied through `/api/journal/announcements`, exposes only date-active items for a Published journal belonging to an active, verified editor. Date boundaries are inclusive and evaluated in UTC. Creating the first announcement adds an Announcements page/menu item to the journal. Preview and ZIP load the live list through frontend GET APIs. No emails are sent merely by creating an announcement.

### Automatic article citation metadata

Article detail, Current, Archives and management responses now include `citation_metadata` in CSL-JSON form. Metadata comes from the saved article and parent journal/volume/issue. Publication date falls back to the saved issue publication date when no article publication date exists. The preview and ZIP render selectable ACM, ACS, APA, ABNT, Chicago, Harvard, IEEE, MLA, Turabian and Vancouver citations using locally bundled citeproc-js/official CSL styles. Legacy `how_to_cite` values remain stored but are not used to format these public citations. No external citation-registration request or DOI minting occurs during formatting. See frontend `CitationFormats.md` for style variants, sources and name parsing.


### Frequency-driven editor issues and active volume rollover (0034)

Editor Issues pages redirect to Volumes. Manual issue creation, editing, deletion and status writes by editors return 403; read-only issue GET endpoints remain for history. Admins retain legacy manual issue management, while generated issue details/status are read-only. An editor assigns an article to a volume with `doi_metadata.publication_date`; issues use calendar periods: Monthly 1-12, Quarterly 1-4, Biannually 1-2, Annually 1. Periods are reused per volume/frequency/start date, with the year included in the issue title. Past automatic periods appear in Archives; future periods remain hidden until their start. Publication-date edits recalculate assignment for editable articles. Existing DOI and registered-content guards remain in force.

A Published, non-archived volume is active. Activating another volume through editor/admin create, edit or status PATCH requires `confirm_archive_active: true` and `expected_active_volume_ids: [ids shown in confirmation]`. Missing/stale confirmation returns 409 without changes. The journal row lock serializes activation, preventing two concurrent active volumes. Previous volumes remain published in Archives with their issues and articles intact. The volume status PATCH additionally accepts `Archived`. The editor Active switch archives on Off and activates on On; new editor volumes default to Active.

Migration 0034 only adds nullable issue period fields and a generated-period uniqueness constraint. It does not silently archive older conflicting active volumes or change any historical issue IDs, article links, PDFs or DOIs. The volume list flags legacy multiple-active records; saving the desired current volume resolves them after confirmation. Editor legacy volume `article_ids` assignment uses article dates and ignores the supplied issue number. Admin legacy volume requests can still supply a manual issue number.


## Editor account settings and journal logos

See AccountSettings.md for the private GET/PATCH /api/v1/editor/account-settings endpoints, read-only editor identity, APC values, BANK_ENCRYPTION_KEYS configuration and PATCH /api/v1/editor/journal/logo?journal_id=ID. Migration 0035 adds encrypted private account settings and nullable journal logo data. Public journal and private journal detail responses now include logo_data_url; bank details remain excluded from both.


## Journal-owned header identity

POST /api/v1/editor/journal accepts description (up to 2000 characters) alongside name. PATCH /api/v1/editor/journal/info accepts journal_name (1-150 characters) and description (up to 2000 characters). The name updates the journal display name while preserving its slug and URL. Name and description override header title/content in the journal template, preview, ZIP export and cached public journal info. Admin template edits preserve these identity fields; shared admin templates remain independent. Existing descriptions fall back to the copied header content until edited. No database migration is needed: descriptions are stored in journal_info JSON.


## Editorial article stages

See ArticleWorkflow.md. Workflow statuses are Submitted, Rejected, Accepted, Approved and Published. Manual decisions and payment approval use dedicated editor endpoints; the generic article save/status APIs cannot bypass them. Legacy UnPublished articles remain supported. Migration 0037 aligns existing workflow labels.
