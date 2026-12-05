# SMTP configuration

All application mail uses `app/emails.py`: verification/contact messages, manuscript attachments, deployment/DOI emails and the author workflow queue.

Docker Compose reads backend `.env`, then frontend `.env.local` (later values take precedence). SMTP values are no longer overwritten in Compose. The API and both mail-processing workers must be recreated after configuration changes; a restart alone does not reload container environment variables.

## Hostinger STARTTLS (port 587)

```dotenv
SMTP_HOST=smtp.hostinger.com
SMTP_PORT=587
SMTP_USERNAME=admin@journalsetu.com
SMTP_PASSWORD="your actual mailbox password"
SMTP_STARTTLS=true
SMTP_SSL=false
EMAIL_FROM=admin@journalsetu.com
CONTACT_TO=admin@journalsetu.com
```

For implicit SSL instead, use port `465`, `SMTP_SSL=true`, and `SMTP_STARTTLS=false`. Do not enable both modes. The SMTP username and From address should match the authenticated mailbox. TLS certificates are verified. Quoted dotenv password values are parsed without the wrapping quotes; keep the actual password in an ignored environment file.

Hostinger reference: https://www.hostinger.com/support/4305847-set-up-hostinger-email-on-your-applications-and-devices/

## Local email capture

For Mailpit in Docker, set host `mailpit`, port `1025`, empty username/password, and both TLS flags false. When running Python directly outside Docker, use host `localhost` for the same published Mailpit port. Mailpit does not deliver to external inboxes.

## Apply and inspect

```sh
docker compose build api doi-worker article-mail-worker
docker compose up -d api doi-worker article-mail-worker
docker compose exec -T api python -m app.smtp_diagnostics
docker compose exec -T api python -m app.smtp_diagnostics --connect
```

The optional `--connect` command negotiates TLS and authenticates only. It never calls MAIL FROM, RCPT TO or DATA and never sends an email. It prints no password, token, email body or recipient list. Safe delivery failure logs include exception type and SMTP response code, without the server response body.

Failed author emails can be retried from article Review & payment. Verification emails can be requested again through Resend verification. Already captured Mailpit messages are not automatically forwarded. Do not replay old messages blindly.
