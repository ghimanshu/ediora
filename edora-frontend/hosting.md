# Hosting Recommendation for JournalSetu

Reviewed: **30 November 2026**. Currency: **INR**, assuming purchase from India. This is a planning guide; no hosting purchase, deployment or application change has been made.

## 1. Recommended purchase

Choose **Hostinger Linux VPS KVM 2**, an Ubuntu LTS installation, **one domain**, and **one paid Hostinger Mail Starter mailbox** initially. Request a **12-month checkout quotation** for the VPS and mailbox. Use a non-premium `.com` if available; the actual name is not yet specified.

My engineering recommendation is to start with approximately **2 vCPU, 8 GB RAM and 100 GB NVMe**, then resize after measuring production usage. This is a starting estimate, not a guaranteed number of editors, journals or visitors. Hostinger's KVM 2 currently has those specifications. [Hostinger VPS plans](https://www.hostinger.com/in/vps-hosting)

Allow approximately **Rs 21,000–28,000 for the first year**, including an illustrative 18% tax allowance, one mailbox and off-server backups. Keep a **Rs 30,000 planning budget** until checkout confirms the actual 12-month price. This is an estimated budget, **not a verified 12-month vendor quote**; the exact assumptions and currently verifiable promotional prices are below.

The recommendation assumes someone can administer Linux/Docker. Server setup, maintenance labour, high-volume transactional email, DOI registration and paid control-panel licences are outside that budget.

## 2. What your project actually needs

The repository contains more than static HTML:

| Component | Current technology / hosting need |
| --- | --- |
| Portal frontend | Next.js 16, React 19, TypeScript; production Node.js runtime for server rendering and internal API routes |
| Backend | Python 3.12, FastAPI, Uvicorn, SQLAlchemy, Psycopg and Alembic |
| Database | PostgreSQL 16; persistent storage and database-aware backups |
| Local deployment | Backend Dockerfile and `edora-backend/compose.yaml`; frontend currently has npm build/start scripts |
| Article storage | PDFs are stored in PostgreSQL, so database growth affects disk and backup costs |
| Deployment versions | Saved journal metadata and website ZIP archives are stored in PostgreSQL; versions can duplicate PDFs |
| Email | SMTP verification, contact messages, manuscript alerts and deployment notifications; portal notifications also persist in the database |
| Journal websites | Multiple editor journals under subdomains; templates/pages and editor data must remain isolated |
| Future DOI processing | Background processing and stable public article landing pages, as proposed in `doi.md` |

A VPS with root access can run this complete Docker stack. Do not choose a plan just because its brochure says “multiple websites”, “Node.js” or “Python”: your purchase must permit your own containers, long-running FastAPI/Node processes, PostgreSQL, persistent volumes and reverse-proxy configuration.

For this architecture I recommend the **Linux VPS product**, rather than ordinary shared, WordPress or website-builder plans from either provider. A managed VPS is an alternative if you need administration support, but obtain a separate quote specifically covering Docker, Python, Next.js, PostgreSQL and backups.

## 3. Hostinger versus GoDaddy

Both vendors offer root-access VPS infrastructure suitable for a self-administered application. The comparison below uses public India pricing, not negotiated or checkout-only offers.

| Provider / plan | Resources | Advertised rate | Advertised commitment and calculated server payment |
| --- | --- | --- | --- |
| **Hostinger KVM 2 — recommended start** | 2 vCPU / 8 GB / 100 GB NVMe | Rs 779/month | **24 months: Rs 18,696 upfront** |
| Hostinger KVM 4 — growth option | 4 vCPU / 16 GB / 200 GB NVMe | Rs 1,099/month | **24 months: Rs 26,376 upfront** |
| GoDaddy VPS 2 vCPU / 4 GB | 2 vCPU / 4 GB / 100 GB NVMe | Rs 1,299/month | **36 months: Rs 46,764 upfront** |
| GoDaddy VPS 4 vCPU / 8 GB | 4 vCPU / 8 GB / 200 GB NVMe | Rs 2,699/month | **36 months: Rs 97,164 upfront** |

Sources: [Hostinger VPS](https://www.hostinger.com/in/vps-hosting), [GoDaddy India VPS](https://www.godaddy.com/en-in/hosting/vps-hosting). Multiplications are this guide's calculations. Taxes and extras must be checked in the cart. These are not identical hardware packages or measured performance benchmarks.

**Why Hostinger:** its listed starting package provides the proposed 8 GB memory allocation with a smaller advertised prepaid commitment. GoDaddy remains technically viable; choose it if a written support/management offer is worth the additional cost to you. Neither root access nor general customer support means the provider will maintain your application/database for you.

Do not buy a cPanel/Plesk licence for the proposed Docker/Caddy deployment unless an administrator specifically needs it. Do not pay for a separate VPS per journal.

## 4. First-year cost and billing traps

### A. Actual 12-month purchase: estimated budget

A confirmed 12-month VPS/mailbox checkout quote was not available from the public pages reviewed. Do **not** multiply the 24/36/48-month promotional rates by 12 and present that as a one-year purchase price.

The following figures are **explicit budgeting assumptions**, not claimed provider tariffs:

| Item | Twelve-month allowance before tax |
| --- | ---: |
| Hostinger KVM 2, assuming Rs 1,000–1,500/month on the selected term | Rs 12,000–18,000 |
| One non-premium `.com` domain allowance | Rs 1,500 |
| One paid mailbox, assuming Rs 100/month | Rs 1,200 |
| Off-server backup storage, assuming Rs 200/month | Rs 2,400 |
| PostgreSQL software, Docker Engine/Compose, Caddy and ACME certificate software | Rs 0 additional licence allowance |
| **Estimated subtotal** | **Rs 17,100–23,100** |
| **With illustrative 18% tax on every line** | **Rs 20,178–27,258** |

Example: if the VPS quote is Rs 1,200/month, the above allowances give **Rs 19,500 before tax / Rs 23,010 with illustrative tax**. The invoice determines actual tax applicability. Backup usage and a premium domain can exceed these allowances.

### B. Verified longer-term VPS offer

The advertised KVM 2 server payment is **Rs 18,696 for 24 months**, equivalent to **Rs 9,348 per year allocated over two years**. You still pay the full two-year amount initially. Its displayed renewal is Rs 1,199/month for the same term: **Rs 28,776 for 24 months**, or Rs 14,388/year allocated, before other charges. [Published VPS billing terms](https://www.hostinger.com/in/vps-hosting)

If you accept that two-year commitment, using the same first-year domain, mailbox and backup allowances gives **Rs 23,796 upfront/first-year cash allocation before tax**, or **Rs 28,079.28 with illustrative 18% tax**. That includes two years of server service but only one year of the other allowances. It is not a one-year package price.

### C. Domain and email offers have separate terms

- Hostinger currently advertises a **Rs 569 `.com` offer for one year for new customers**. Its domain table lists **Rs 1,499/year renewal**. Availability, account eligibility and the final cart control the price. The Rs 1 headline offer requires a three-year term. [Domain pricing](https://www.hostinger.com/in/domain-name-search)
- VPS domain promotions may cover selected extensions, such as `.cloud` or `.tech`; do not assume the desired `.com` is included. Budget the domain separately unless the cart confirms it. [Domain inclusion terms](https://www.hostinger.com/in/domain-name-search)
- Hostinger Mail Starter currently advertises **Rs 29/mailbox/month on 48 months**, paid **Rs 1,392 upfront**, renewing at **Rs 69/month for that term**. That is not a verified Rs 348 one-year purchase. [Mail pricing](https://www.hostinger.com/in/business-email)
- As a separately priced email alternative, GoDaddy Pro Light advertises **Rs 39/mailbox/month for the first one-year term**, calculated **Rs 468/year before tax**. Verify SMTP permissions, renewal, aliases and sending limits before pairing it with a Hostinger VPS. [GoDaddy email](https://www.godaddy.com/en-in/email/professional-business-email/titan-email)

All services need not be purchased from one vendor. There is no benefit in paying for duplicate web hosting merely to obtain a promotional domain or inbox.

## 5. One domain with many editor subdomains

Register one root domain, for example `yourjournalplatform.com`. Use:

| Purpose | Example |
| --- | --- |
| Portal, login and internal API | `portal.yourjournalplatform.com` |
| Journal A | `economics-a8b4c2d1.journals.yourjournalplatform.com` |
| Journal B | `science-e3f6g7h8.journals.yourjournalplatform.com` |
| Admin/support email | `support@yourjournalplatform.com` |

Subdomains do not require a separate domain registration fee each. They consume server/DNS capacity and require routing and certificates; they are not a promise of unlimited hosting resources. A new journal does not require another Node/Python/PostgreSQL stack.

Recommended DNS design:

```text
A   portal          -> VPS public IPv4
A   journals        -> VPS public IPv4
A   *.journals      -> VPS public IPv4
MX/TXT              -> values supplied by the email provider
```

Use wildcard DNS with an explicit application/web-server hostname allowlist. Unknown journal hosts must return 404. `*.journals.yourjournalplatform.com` certificates cover one additional label, not arbitrary nesting. Use ACME DNS-01 with a DNS provider/API supported by the chosen proxy for wildcard certificates; otherwise provision individual journal certificates and renew them automatically.

DNS and HTTPS alone do not select the journal or publish an approved version. The existing **Request to deploy** workflow saves a version and notifies admins; it does not automatically provision a subdomain. Clean subdomain routing and approved-version deployment still need implementation/operations as described below. Existing `publish.md` and `ManualPublish.md` contain earlier design guidance; reconcile their historical feature descriptions with the current code before using them.

## 6. Production architecture

```text
Visitors / editors / admin
             |
      DNS + HTTPS proxy (Caddy or Nginx)
             |
      +------+--------------------------+
      |                                 |
portal host                       approved journal hosts
      |                                 |
Next.js frontend                  static release folders OR
      | internal /api/*           host-aware journal renderer
      +------------------------+--------+
                               |
                       private FastAPI service
                               |
                       private PostgreSQL 16
                               |
                    encrypted off-server backups

Backend -> authenticated SMTP provider -> recipient inboxes
```

A static journal's JavaScript must call the portal's **internal APIs**, which forward to FastAPI. Never embed backend private addresses, database credentials or editor/admin tokens in downloaded websites. Public submission remains CAPTCHA protected; public feeds must enforce the journal/editor publication rules.

Build production images in CI where possible rather than compiling Next.js on a memory-constrained production host. Keep database/certificate volumes persistent across container replacement. A single VPS is an economical starting architecture with a single-server failure risk; it is not a high-availability service.

## 7. Email functionality

Start with a mailbox such as `support@yourjournalplatform.com`; use aliases only if the plan permits them. Separate private inboxes for different staff/editors require separate paid mailboxes. Editors receiving notifications at their existing email addresses do not need a mailbox on your domain.

Use authenticated SMTP for verification, submission and deployment messages, not a public mail server on the VPS. Hostinger permits solicited transactional messages within plan limits. [Email sending policy](https://www.hostinger.com/support/1583510-is-mass-mailing-supported-at-hostinger/)

The currently documented Starter mailbox has **5 GB storage, 1,000 outbound messages/day and 5 aliases**; messages and attachments also have size limits. Check the actual purchased account's limits and allowed usage. [Hostinger Mail limits](https://www.hostinger.com/support/4625828-parameters-and-limits-of-hostinger-email/)

Configure MX, SPF, DKIM and DMARC using the mail provider's values. Test receiving replies and delivery to external inboxes. If transactional volumes or delivery requirements exceed mailbox service limits, use a dedicated transactional SMTP service; its costs are additional and depend on message volume. Keep portal notifications independent of email success, as the application already does.

## 8. Purchasing and launch steps

1. Choose the root domain and confirm it is non-premium and available.
2. Open Hostinger KVM 2 and select **12 months** if the one-year commitment is your requirement; record the total due and the actual renewal term/rate.
3. Compare that quote with the verified two-year offer, comparing **cash due now**, not just the headline monthly price.
4. Select a nearby available region for your expected readership; confirm latency and data-residency needs before paying.
5. Add the domain and one mailbox. Check whether any domain promotion genuinely applies; remove unnecessary panel, builder and duplicate hosting extras.
6. Confirm the complete first-year invoice against the budget, tax treatment, backup policy and renewal prices. Purchase only after those match your requirements.
7. Provision Ubuntu LTS, SSH keys, a non-root administrator and Docker Engine/Compose. Keep only necessary public ports open; restrict SSH access.
8. Deploy the portal, API and database using a production Compose configuration. Apply the required configuration changes below before opening registration.
9. Configure DNS, HTTPS and SMTP. Validate login, verification, manuscript PDF submission, notifications and journal previews.
10. Establish off-server backups and successfully restore a test database before accepting production research content.
11. Process the first editor deployment manually, verify the exact approved version, then add hostname automation only after this process is reliable.

## 9. Deploying an editor's journal

1. Editor saves content, marks the journal Published and submits **Request to deploy**.
2. Admin reviews the saved V1/V2 request, rather than relying on the editor's subsequently changed live workspace.
3. Reserve a unique, validated hostname; associate it with the journal and approved deployment version. Reject reserved names such as `portal`, `admin`, `mail` and `api`.
4. Prepare an artifact/renderer from that exact snapshot. The current saved-version preview deliberately disables scripts and submission forms: it is a read-only preview, not an automatically provisioned production site. Production packaging must deliberately restore permitted public functions where required.
5. Choose whether Current/Archives/journal-info remain live API-driven or are frozen with the release, and record this in the publication settings. Do not silently mix an old version's pages with the latest mutable content.
6. Serve static release folders from the proxy, or implement host-to-approved-version routing in the app. Static folders are simpler for manual operation; dynamic rendering is easier to centralise once implemented.
7. Activate the hostname, issue HTTPS, test menus/downloads/PDF viewing/CAPTCHA, then record the deployment URL/version and notify the editor.
8. Keep the previous release for rollback. A new approved version switches the release atomically; editor edits should not overwrite a live approved release by accident.

## 10. Capacity, backups and recurring costs

Monitor memory, CPU, disk, database size, certificate expiry, SMTP errors and backup success. Upgrade when measured limits justify it. As an engineering trigger, sustained memory pressure or disk approaching 70–75% should prompt investigation and capacity planning, not waiting for an outage.

Remember that PDFs and version archives are database data: 1,000 PDFs averaging 2 MB are roughly 2 GB before database overhead; ten full versions including those PDFs could add roughly 20 GB. This example is arithmetic, not a prediction of your actual archive size.

Keep daily PostgreSQL backups outside the VPS, use retention appropriate to research records, encrypt them and perform restore drills. Host-level snapshots supplement rather than replace database-aware backup/restore procedures. Record the cost of longer retention as storage grows.

Do not assume free domain/mailbox trials renew for free. Budget separate server, domain, email and backup renewals; re-check prices at renewal time. Administration labour and recovery time also matter when comparing managed and unmanaged offers.

## 11. Required backend and deployment preparation

These are proposed deployment tasks, not changes executed by this document:

- Create production Compose configuration for proxy, Next.js, FastAPI and PostgreSQL. Use the supported production Node runtime for the installed Next.js release; the backend image currently uses Python 3.12.
- Replace the development database password. Keep PostgreSQL and FastAPI private on the Docker network; do not expose 5432/8000 publicly. When all services run in Docker, `BACKEND_URL` must use the API service hostname, not container-local `localhost`.
- Set frontend `APP_ORIGIN=https://portal.yourjournalplatform.com`, `BACKEND_URL=http://api:8000`, `COOKIE_SECURE=true` and the shared server-only `INTERNAL_API_KEY`. Preserve frontend -> internal API -> backend routing.
- Set backend `FRONTEND_URL` to the production portal and `DATABASE_URL` to the private PostgreSQL service with production credentials. Keep secrets out of Git and static journal bundles.
- The current Compose file overrides SMTP to Mailpit, the frontend origin to localhost and the database URL to development credentials. Environment-file edits alone will not override those explicit Compose values: remove/replace the overrides in the production definition. Mailpit captures development mail; it does not deliver production messages.
- Configure a real SMTP account. For a Hostinger mailbox, the provider documents `smtp.hostinger.com`, port `587`, TLS/STARTTLS. This matches the backend's current STARTTLS option; confirm account-specific settings. Set `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_STARTTLS=true`, `EMAIL_FROM` and `CONTACT_TO` accordingly. [SMTP configuration](https://www.hostinger.com/support/1575756-how-to-get-email-account-configuration-details-for-hostinger-email/)
- Run Alembic migrations as a controlled release step with backups, health checks and rollback planning. Review the backend image's startup migration behaviour before adding multiple API replicas.
- Add hostname/publication mapping and production artifact handling for approved journal versions. Keep private draft/version previews protected. Review existing proxy/CSP/header rules and rate limits for subdomain use.
- Add restart policies, log rotation, disk alerts, HTTPS renewal checks and off-server database backups. Introduce durable job processing if DOI deposits or reliable queued email are implemented.
- Before launch, exercise isolation between editors, Published/UnPublished visibility, deletion safeguards, PDF access and backup restoration. Future DOI destinations need stable public landing pages, as described in `doi.md`.
