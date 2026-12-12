# JournalSetu editor permissions and plan mapping

Reviewed against the application source on 12 December 2026.

## Scope and interpretation

This is a capability inventory and proposed plan entitlement map, not a statement that plan restrictions are already enforced. The current editor APIs primarily enforce authentication, role, journal ownership and workflow status. The reviewed code does not establish a complete purchased-plan/add-on entitlement system.

**Included** means part of the proposed baseline or explicitly included in pricing. **Add-on** means separately offered in the current plan's add-on list. **Not listed** means pricing does not currently offer it for that plan. **Conflict** means pricing definitions disagree.

Account access, editorial permissions and purchased services are separate concepts. Domain setup, hosting, logo design, indexing assistance and support are service entitlements; they do not grant administrator powers.

## Current plans

| Plan | Annual base fee | Inheritance |
| --- | ---: | --- |
| Basic | ₹9,999 | Core editor workspace |
| Standard | ₹24,999 | Everything in Basic, plus Standard services |
| Premium | ₹44,999 | Everything in Standard, plus Premium services |

Prices are copied from `src/components/PricingCalculator.tsx`. This document does not resolve add-on billing or per-article charge discrepancies.

## Core editor permission matrix

The pricing page describes an editor section and journal management in Basic, inherited by Standard and Premium. The detailed permissions below are mapped to that shared core as a proposed baseline; pricing does not individually enumerate each action.

All permissions are limited to the editor's own account and journals. Workflow prerequisites still apply even where a plan includes permission.

| Permission key | Editor action | Basic | Standard | Premium | Current behavior / limits |
| --- | --- | --- | --- | --- | --- |
| account.sign_in | Sign in and sign out | Included | Included | Included | Verified, active account and allowed approval status required |
| account.verify_email | Verify email and request a new verification link | Included | Included | Included | Registration sends verification directly; no new-editor admin registration review |
| profile.view | View registered profile | Included | Included | Included | Name and email are read-only in the current profile UI |
| profile.update | Update phone and gender | Included | Included | Included | Use the editor profile screen |
| account.bank.manage | View, save, replace and remove own bank details | Included | Included | Included | Bank details are encrypted in storage |
| account.apc.manage | Configure default article publication charge and currency | Included | Included | Included | Separate from purchasing a JournalSetu plan |
| checkout.continue | Review selected plan/add-ons and request payment instructions | Included | Included | Included | Checkout currently sends a contact request; not a full purchase ledger |
| notifications.view | View own notification inbox, filter and paginate | Included | Included | Included | Notifications belong to the signed-in account |
| notifications.mark | Mark a notification read/unread or mark all as read | Included | Included | Included | No editor notification deletion API in the reviewed proxy |
| journal.list | List and open own journals | Included | Included | Included | Does not grant access to another editor's journals |
| journal.create | Create a journal and choose initial template/pages | Included | Included | Included | Basic advertises setup assistance for one journal; no purchased journal-count enforcement established |
| journal.info.update | Edit identity, description, level and publication frequency | Included | Included | Included | Journal publication checks apply |
| journal.publishing.update | Edit language, policies and publishing information | Included | Included | Included | Required publication information must be completed |
| journal.board.update | Manage editorial-board information and associated journal settings | Included | Included | Included | Board entries do not themselves grant account roles |
| journal.logo.upload | Upload/update the journal logo | Included | Included | Included | Distinct from purchasing logo-design services |
| journal.preview | Preview own journal website | Included | Included | Included | Preview is separate from external deployment |
| journal.publish | Publish/unpublish own journal | Included | Included | Included | Required journal information must pass validation |
| journal.delete | Delete own journal | Included | Included | Included | Destructive action; existing safeguards and record dependencies apply |
| template.preview | View the assigned journal template/design | Included | Included | Included | Editor template tab is currently read-only |
| pages.library.view | View available page library content | Included | Included | Included | Library editing remains admin-only |
| pages.create | Create a private journal page | Included | Included | Included | Journal-specific content |
| pages.library.add | Add a personal copy of a library page | Included | Included | Included | Does not modify the shared library |
| pages.update | Edit own journal page title, slug and content | Included | Included | Included | Built-in/system pages have editing restrictions |
| pages.order | Reorder journal pages | Included | Included | Included | Order validation applies |
| pages.visibility | Activate/deactivate journal pages | Included | Included | Included | Controls website visibility |
| pages.delete | Delete editable private journal pages | Included | Included | Included | Shared/admin copies and built-in pages have restrictions |
| volumes.manage | List, create, edit and delete volumes | Included | Included | Included | Existing dependency/deletion checks apply |
| volumes.status | Activate, archive and change permitted volume status | Included | Included | Included | Submission requires exactly one active volume |
| issues.manage | View and manage issue records where supported | Included | Included | Included | Current issue assignment follows frequency/calendar; do not treat automatic assignment as unrestricted manual control |
| articles.list | List, search/filter and open own journal articles | Included | Included | Included | Includes submissions received through journal websites |
| articles.submit | Submit a new manuscript for an owned journal | Included | Included | Included | Heading, author details, abstract, keywords and manuscript requirements apply |
| articles.revise | Update manuscript heading/authors and upload revisions | Included | Included | Included | Submitted/rejected stages; rejected submissions require revised manuscript |
| articles.documents.read | Download Word manuscript, view final PDF and acceptance letter | Included | Included | Included | Document availability and ownership checks apply |
| articles.reviewer_copy | Prepare an anonymized reviewer document or explicitly use original | Included | Included | Included | Submitted stage and anonymity confirmation rules apply |
| reviewers.list | View eligible reviewers and expertise | Included | Included | Included | Verified/active reviewers and journal eligibility rules |
| reviewers.assign | Assign a reviewer with a due date | Included | Included | Included | Prepared reviewer manuscript and Submitted status required |
| reviewers.reassign | Reassign an overdue, unreviewed assignment | Included | Included | Included | Cannot reassign completed/revoked assignments |
| reviewers.assessment.read | Read reviewer comments and assessment status | Included | Included | Included | Own journal article only |
| reviewers.assessment.email | Email a reviewer assessment through the provided action | Included | Included | Included | Subject to assignment/article checks |
| articles.accept | Accept a submitted manuscript with charges/instructions | Included | Included | Included | Author contact details required |
| articles.reject | Reject with editorial comments | Included | Included | Included | Submitted-stage decision |
| articles.payment.reference | Record an article payment transaction reference | Included | Included | Included | Only while article payment is awaited |
| articles.payment.review | Confirm payment or return it with an explanation | Included | Included | Included | Manual receipt verification; transaction reference required unless waived |
| articles.metadata.update | Edit permitted publication metadata and upload final PDF | Included | Included | Included | Article state and DOI restrictions apply |
| articles.publish | Publish/unpublish approved articles | Included | Included | Included | Payment approval, final PDF and saved metadata prerequisites apply |
| articles.delete | Delete eligible article records | Included | Included | Included | Destructive; backend record-state and dependency checks apply |
| articles.history.read | View article workflow history and email delivery status | Included | Included | Included | Own journal article only |
| articles.emails.retry | Retry eligible failed article emails | Included | Included | Included | Uses workflow retry endpoint |
| announcements.manage | List, create, edit and delete journal announcements | Included | Included | Included | Own journals; includes dates and announcement content |
| email_templates.manage | View and customize journal email template copies | Included | Included | Included | Platform/account templates remain administrator-managed |
| deployment.request | Request deployment of a saved journal version | Included | Included | Included | Journal must be published; request snapshots the version |
| deployment.status.read | View deployment requests, version status and live URL | Included | Included | Included | Admin completes deployment |

## Plan service and advanced-feature matrix

These entries reflect pricing definitions. Inclusion in pricing is not proof of a working integration or enforced entitlement check.

| Service / feature | Basic | Standard | Premium | Scope / qualification |
| --- | --- | --- | --- | --- |
| Journal setup assistance | Included | Included | Included | Basic specifies assistance for one journal; higher plans inherit it |
| 15 standard page templates | Included | Included | Included | Template offering, not an established 15-page creation limit |
| Mobile-friendly journal website | Included | Included | Included | Website presentation |
| JournalSetu subdomain | Included | Included | Included | Inherited from Basic |
| Zenodo integration / DOI request support | Included | Included | Included | Editor submits request; administrator/provider processes it |
| Custom domain registration and setup | Add-on | Included | Included | Standard specifies one domain |
| Hosting with SSL | Add-on | Included | Included | Infrastructure service |
| Crossref integration and DOI support | Add-on | Included | Included | Pricing entitlement; verify configured provider support before promising registration |
| Manuscript-to-PDF creation | Add-on | Included | Included | Distinct from uploading/downloading an existing PDF |
| Author Matrix | Add-on | Included | Included | Advertised feature; dedicated implementation/entitlement gating not established by this review |
| ISSN assistance | Add-on | Included | Included | Issuing authority decides approval |
| Logo-design service (3 concepts) | Add-on | Included | Included | Distinct from uploading an existing logo |
| Official email setup | Add-on | Not listed | Included | Standard add-on list currently omits this service |
| Google Scholar indexing assistance | Add-on | Not listed | Included option | Premium describes Google Scholar or DOAJ; acceptance is external |
| DOAJ indexing assistance | Add-on | Not listed | Included option | Pricing does not clearly promise both services in Premium |
| ORCID linkage | Add-on | Add-on | Included | Distinct from ordinary author-contact entry |
| Optional email alerts | Add-on | Add-on | Included | Required account verification and editorial workflow emails are core system messages |
| User statistics | Add-on | Add-on | Included | Advertised activity reporting |
| Special Issue features | Add-on | Add-on | Included | Distinct from ordinary volumes and automatically assigned issues |
| Support and maintenance | Add-on | Add-on | Included | Service entitlement |
| Payment Gateway Integration | Add-on | Add-on | Conflict | Premium detailed features include it, but Premium add-ons also charge for it |

## DOI and PDF permissions

| Permission key | Action | Plan rule | Authority boundary |
| --- | --- | --- | --- |
| doi.metadata.prepare | Prepare article DOI metadata and review request status | Basic, Standard and Premium inherit Zenodo support; Crossref follows the service matrix | Provider, article approval and metadata validation apply |
| doi.request.submit | Submit a DOI registration request | Same as above | Submission does not mint a DOI automatically |
| doi.version.request | Request a new scholarly version where supported | Inherited DOI workflow; subject to provider/service configuration | Earlier registration must be complete; administrator processes registration |
| pdf.generate | Generate a manuscript PDF using available templates | Basic add-on; Standard/Premium included in proposed entitlement mapping | Current API availability must not be mistaken for paid-plan enforcement |
| pdf.template.use | Use available publication PDF templates | Follows PDF service entitlement | Editors cannot create/edit the shared PDF-template library |

## Administrator-only boundaries

Editors do not have permission to:

- Change their account role, active status or approval status, or approve their own plan payment.
- Manage global users, shared page libraries, shared website templates or shared PDF templates.
- Change the assigned journal template after creation: the editor template endpoint explicitly rejects this action; the current UI directs editors to an administrator.
- Read/edit another editor's journal, bank settings, articles or private notifications.
- Export journal website ZIPs through the current administrator export endpoint.
- Mark deployment requests deployed, set deployment completion/live URL or manage saved deployment artifacts.
- Prepare/initiate/publish/reconcile DOI registrations, perform administrator retries or process DOI corrections through admin-only routes.
- Edit platform-wide email templates or SMTP configuration.
- Treat editorial-board membership as permission to administer user accounts.

## Gaps and decisions still required

- Implement and verify server-side plan/add-on enforcement before using this matrix as an access-control guarantee. Frontend visibility alone is insufficient.
- Define purchased journal/domain/email quotas, renewal/expiry behavior and how activated add-ons are assigned to a journal/account.
- Resolve the Premium payment-gateway conflict and the missing Standard email/indexing add-on options.
- Keep core verification, purchase notifications and essential manuscript workflow messages available independently of optional paid email-alert services.
- The requested plan-payment approval gate is not established by the current authentication checks. Registration approval status and a verified plan payment must be modeled separately.
- The current checkout uses temporary browser selection storage and a contact request. A notification link alone does not restore the complete selection on another browser/device or create a durable purchase record.
- Do not infer dedicated implemented statistics, Author Matrix, special-issue or provider integrations solely from pricing copy.
- Update this document whenever pricing or editor actions change.

## Source references

- `src/components/PricingCalculator.tsx`: plan prices, inclusions and add-ons.
- `src/app/dashboard`, `EditorProfile.tsx`, `JournalDetails.tsx`, `JournalPagesPanel.tsx`: editor screens and UI restrictions.
- `ManuscriptWorkspace.tsx`, `ReviewerAssignments.tsx`, `JournalDeployments.tsx`, `EmailTemplates.tsx`, `Notifications.tsx`: editorial and operational actions.
- `src/app/api/[...path]/route.ts`: internal proxy method/route allowlist.
- `../edora-backend/app/routes.py`, `journal_routes.py`, `article_workflow.py`, `reviewer_routes.py`, `notification_routes.py`: authentication, ownership and workflow restrictions.

