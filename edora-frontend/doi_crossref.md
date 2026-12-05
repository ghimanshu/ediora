# Register an Article DOI through Crossref

Reviewed: **1 December 2026**. Documentation only: no application code, database changes, provider accounts or DOI deposits have been created by this guide.

## 1. Understand the process

For this workflow, the publisher chooses a unique DOI under an authorised prefix, then registers it by depositing article metadata with Crossref. A locally generated number or `https://doi.org/...` link is only a candidate until registration succeeds.

Unlike a Zenodo deposit, this workflow registers metadata and a publisher-controlled destination; it does not upload the article PDF to Crossref for hosting. Keep the article on your journal website. The proposed JournalSetu request and approval workflow in this document is not implemented yet.

## 2. Obtain publisher access

1. Confirm which legal publisher is responsible for the journal.
2. Join Crossref directly or through an appropriate sponsor, obtain an assigned prefix and confirm your authority to register the journal's content.
3. Obtain deposit credentials with the required role. Record the depositor name, monitored reporting email and registrant/publisher identity.
4. Confirm current membership and registration charges before production use; they are separate from website hosting.
5. Arrange a Crossref test account before testing automation. Do not assume production credentials work in the test system.

Sources: [member setup](https://www.crossref.org/documentation/member-setup/), [fees](https://www.crossref.org/fees/).

Publisher secrets belong on the backend. Editors do not need the publisher's Crossref password, and public metadata lookup access does not grant registration permission.

## 3. Prepare the article and its public page

Collect the approved article title, structured ordered authors, journal title, verified ISSN/eISSN where applicable, publication dates, volume/issue, pages or article number, and relevant abstract, references, funding and licence information. Do not invent missing bibliographic values.

Publish an article-specific HTTPS landing page. It should identify the work, provide full bibliographic details, display the registered DOI when available and offer access to the full text. It must work without an editor login. A localhost preview, extracted ZIP file or temporary admin version preview is unsuitable. Crossref discourages pointing the DOI directly to a PDF. [Landing-page guidance](https://www.crossref.org/documentation/member-setup/creating-a-landing-page/)

Proposed destination example:

```text
https://journals.example.org/articles/<immutable-article-public-id>
```

This route is illustrative, not an existing JournalSetu endpoint. Keep journal/editor identity derived from the article record. Require admin review of deletion, unpublishing and domain changes so registered destinations do not disappear.

Our initial application policy should require a Published journal/article and an assigned Published or Archived volume. These are proposed product rules for final articles, not a statement that Crossref only supports this publication model.

## 4. Choose and reserve a DOI candidate

1. Check whether this exact article already has a DOI. If so, verify and maintain that identifier rather than registering another for the same work.
2. Use only the prefix assigned/authorised for this publisher.
3. Generate a short opaque suffix, such as `q7m2x9k4`, and enforce case-insensitive uniqueness in local storage.
4. Save the candidate against the article request before attempting a deposit.
5. Keep the same candidate through retries, corrections and website deployments.

Illustrative structure:

```text
Identifier: <assigned-prefix>/q7m2x9k4
Link:       https://doi.org/<assigned-prefix>/q7m2x9k4
```

The prefix placeholder is not an issued DOI. Do not use someone else's example prefix. Crossref recommends opaque suffixes and treats DOI names as persistent. [DOI construction](https://www.crossref.org/documentation/member-setup/constructing-your-dois/)

## 5. Build and validate the deposit XML

Use Crossref's supported journal-article schema. The template below illustrates a single article using schema 5.4.0; it is not submission-ready until every example/placeholder is replaced and the document is validated against the selected XSD. Version 5.4.0 is an example, not a claim that it is the latest version.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<doi_batch xmlns="http://www.crossref.org/schema/5.4.0"
           xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
           xsi:schemaLocation="http://www.crossref.org/schema/5.4.0 https://www.crossref.org/schema/deposit/crossref5.4.0.xsd"
           version="5.4.0">
  <head>
    <doi_batch_id>journalsetu-request-42-attempt-1</doi_batch_id>
    <timestamp>20261201090000</timestamp>
    <depositor>
      <depositor_name>Example Publisher Depositor</depositor_name>
      <email_address>doi-admin@example.org</email_address>
    </depositor>
    <registrant>Example Publisher</registrant>
  </head>
  <body>
    <journal>
      <journal_metadata language="en">
        <full_title>Example Journal</full_title>
      </journal_metadata>
      <journal_issue>
        <publication_date media_type="online">
          <month>12</month><day>01</day><year>2026</year>
        </publication_date>
        <journal_volume><volume>1</volume></journal_volume>
        <issue>1</issue>
      </journal_issue>
      <journal_article publication_type="full_text">
        <titles><title>Example Article Title</title></titles>
        <contributors>
          <person_name sequence="first" contributor_role="author">
            <given_name>Anika</given_name><surname>Sharma</surname>
          </person_name>
          <person_name sequence="additional" contributor_role="author">
            <given_name>Himanshu</given_name><surname>Jain</surname>
          </person_name>
        </contributors>
        <publication_date media_type="online">
          <month>12</month><day>01</day><year>2026</year>
        </publication_date>
        <doi_data>
          <doi>ASSIGNED_PREFIX/q7m2x9k4</doi>
          <resource>https://journals.example.org/articles/immutable-id</resource>
        </doi_data>
      </journal_article>
    </journal>
  </body>
</doi_batch>
```

This omits an ISSN rather than inventing one; supply the verified identifier for the actual journal when appropriate. Follow the schema for additional fields, element order and namespaces. Use a unique batch ID and filename; increment the metadata timestamp for updates. References: [journal/article markup](https://www.crossref.org/documentation/schema-library/markup-guide-record-types/journals-and-articles/), [5.4.0 example namespace](https://www.crossref.org/documentation/schema-library/markup-guide-metadata-segments/references/).

Proposed local checks: escape XML using a library, disable external entity loading, validate against a pinned XSD, compare the metadata/PDF revision with the approved editor request, and ask the admin to confirm production registration. Keep the exact payload/hash for audit.

## 6. Submit the XML through HTTPS

| Environment | Deposit URL |
| --- | --- |
| Test | `https://test.crossref.org/servlet/deposit` |
| Production | `https://doi.crossref.org/servlet/deposit` |

Use **POST multipart/form-data**:

| Form field | Value |
| --- | --- |
| `operation` | `doMDUpload` |
| `login_id` | Authorised role login, or personal `email/role` as configured |
| `login_passwd` | Deposit password |
| `fname` | XML file upload |

Illustrative HTTP request:

```http
POST /servlet/deposit HTTP/1.1
Host: test.crossref.org
Content-Type: multipart/form-data; boundary=JOURNALSETU_BOUNDARY

--JOURNALSETU_BOUNDARY
Content-Disposition: form-data; name="operation"

doMDUpload
--JOURNALSETU_BOUNDARY
Content-Disposition: form-data; name="login_id"

<AUTHORISED_LOGIN>
--JOURNALSETU_BOUNDARY
Content-Disposition: form-data; name="login_passwd"

<SECRET_PASSWORD>
--JOURNALSETU_BOUNDARY
Content-Disposition: form-data; name="fname"; filename="journalsetu-request-42-attempt-1.xml"
Content-Type: application/xml

<validated XML document>
--JOURNALSETU_BOUNDARY--
```

Let the HTTP library construct the multipart boundary. Credentials are form fields, not a Zenodo-style Bearer token or a public REST API key. Never log request bodies containing passwords. See [Crossref HTTPS deposit documentation](https://www.crossref.org/documentation/register-maintain-records/direct-deposit-xml/https-post/).

Save the returned receipt and tracking information. A received/queued acknowledgement is **not** proof of registration. [Submission receipt versus processing success](https://support.crossref.org/hc/en-us/articles/215767483-Did-my-Submission-Work)

## 7. Retrieve the processing result

Crossref's XML workflow produces a submission log. Admins can inspect it in the Crossref admin tool, receive it by email, or retrieve it using the documented reporting interface. Prefer the unique submitted filename for tracking.

Production reporting request shape:

```http
GET https://doi.crossref.org/servlet/submissionDownload?usr=<URL_ENCODED_LOGIN>&pwd=<URL_ENCODED_PASSWORD>&file_name=<UNIQUE_XML_FILENAME>&type=result
```

`type=contents` retrieves the submitted XML instead. A batch ID may be used as an alternative tracking key, but filenames can identify submissions before parsing. See [submission queue and log](https://www.crossref.org/documentation/content-registration/verify-your-registration/submission-queue-and-log/).

**Credential handling:** this reporting interface documents credentials in the query string. Invoke it only server-side; redact URLs from logs, traces and errors. Never open a real credential-bearing URL in an editor's browser. For test reporting, confirm the configured test account/interface with Crossref rather than assuming production reporting will contain test deposits.

Read the individual article's diagnostic, not merely the batch status. Check failure/success counts and investigate warnings. An XML validation failure must be corrected before retry. [Interpreting submission logs](https://www.crossref.org/documentation/register-maintain-records/verify-your-registration/interpret-submission-logs/)

## 8. Verify and attach the DOI

After a successful item-level registration result:

1. Open `https://doi.org/<registered-doi>` and confirm the intended article landing page.
2. Retrieve the production metadata with the public lookup API:

   ```http
   GET https://api.crossref.org/works/<registered-doi>?mailto=doi-admin@example.org
   User-Agent: JournalSetuDOI/1.0 (+https://portal.example.org)
   ```

3. Compare DOI, title, authors and destination with the approved request. Lookup/index propagation may lag; an immediate missing record should trigger verification retries, not a new DOI.
4. Save the verified DOI and registration evidence against the same article; derive the public URL as `https://doi.org/<doi>`.
5. Mark the request Registered and notify the editor through email and an unread portal notification.

The [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) retrieves metadata; it is not a JSON DOI-creation endpoint. Production DOI resolution/lookup must not be used as the success test for a sandbox deposit.

## 9. Manual alternative

For initial small-volume use, the admin may use [Crossref Metadata Manager](https://www.crossref.org/documentation/register-maintain-records/metadata-manager/) at `https://manage.crossref.org/` instead of building XML automatically:

1. Sign in with authorised credentials and choose **New Record -> Journal Article**.
2. Enter the journal/article metadata, candidate DOI and landing-page URL. This tool requires a journal ISSN.
3. Review and submit; inspect its success/error result and available admin-tool evidence.
4. Return to JournalSetu's proposed request screen, verify the registered record and complete the same request.

Manual registration is not permission to attach an arbitrary pasted link. All verification and notification steps still apply.

## 10. Recovery and long-term maintenance

Proposed operating rules for JournalSetu:

| Situation | Action |
| --- | --- |
| Missing metadata | Ask editor for information; keep the same request |
| Invalid XML | Correct and revalidate; retain the reserved candidate DOI |
| Password/permission problem | Verify role/prefix access without exposing secrets |
| Deposit timeout | Reconcile the original filename/batch before resubmitting |
| Unclear result | Keep Registration Uncertain until admin reconciliation |
| Confirmed failed deposit | Retry with an audited new attempt, same article DOI |
| Successful registration, delayed lookup | Retry verification with bounded backoff |
| Metadata or domain change | Update the existing DOI's metadata/destination; do not mint a replacement automatically |

Keep accepted payloads, request revisions, attempt filenames, provider references and sanitised diagnostics. Prevent concurrent registration attempts for the same article. Use durable background jobs and idempotent local transitions; do not assume the provider supports a custom idempotency header.

A DOI remains associated with the scholarly record through withdrawal/retraction. Preserve a suitable landing/notice page rather than allowing an ordinary delete/unpublish action to break the link. Journal deployment V1/V2 numbers do not create new article DOIs.

## 11. Proposed JournalSetu integration boundaries

These are planning notes only. Browser requests must use **frontend internal API -> Python backend/job -> Crossref**. No provider credential belongs in a client bundle or downloaded website.

Keep the article's journal URL, PDF URL and DOI separate. Persist the request's owner, article revision, approved metadata, prefix/candidate, review state, deposit attempt and verified result. Permit only authorised admins to submit/complete registration; an editor can request only their own article and cannot forge Registered status.

Use the existing email/unread notification pattern for submission, acknowledgement, information requests, rejection and completion. Preserve frozen deployment versions; expose a newly registered DOI through live feeds or a new approved export/deployment as appropriate.

## 12. End-to-end workflow in simple words

**The steps below describe the planned portal experience, not functionality already added.**

### What the editor does

1. Log in to JournalSetu and open **Manage Articles**.
2. Select the article, finish its details and PDF, and make sure it meets the publication requirements.
3. Check that the same article does not already have a DOI.
4. Click **Request DOI**, choose **Crossref** where available, review the details and confirm.
5. Receive a request reference, email and unread notification. The article shows **Requested**.
6. If the admin asks for corrections, update the details and resubmit the same request.
7. Watch the status change to **Under Review**, then **Registering**. Do not submit another request just because registration takes time.
8. When registration is verified, receive an email and unread notification. Open the article to copy or open its DOI link.

The editor does not need a Crossref password or direct contact with its deposit API.

### What the admin does

1. Receive the editor's request in **DOI Requests** and Notifications.
2. Open that exact article and check its authors, journal, publication details, rights and public article page.
3. Ask for missing information or reject with a clear reason if necessary.
4. Approve the details and reserve one DOI under the publisher's authorised prefix.
5. Confirm registration, then submit metadata through the API or Metadata Manager.
6. Check Crossref's final processing result and verify the DOI reaches the correct article.
7. Complete the request. JournalSetu saves the verified DOI on the editor's article and sends the editor an email and unread notification.

The admin can also start the same process for an eligible article without waiting for an editor request.

### Example journey

**Editor selects article -> Request DOI -> Admin reviews -> Corrections if needed -> Admin registers with Crossref -> Registration verified -> DOI saved on article -> Editor notified -> Reader opens DOI.**

In simple words: **the editor asks, the admin checks and registers, and the editor receives the working DOI link.**
