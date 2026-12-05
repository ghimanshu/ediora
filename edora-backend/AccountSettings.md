# Editor account settings and journal logos

Editors open **My account** in the top navigation. Profile name and email are read-only and changes are rejected by the editor API. Phone and gender remain editable. Article publication charges (APC) are stored per editor as an exact decimal amount with a three-letter currency code; no payment collection is performed.

The **Bank details** tab supports account holder, bank, account number, country, branch, IFSC/routing/sort code, SWIFT and IBAN. Only the authenticated editor can retrieve, replace or remove their details. Bank information is not included in account identity responses, public journal APIs, emails, deployment snapshots or ZIP exports. Responses use Cache-Control: no-store. Use HTTPS in production.

## Encryption configuration

Set `BANK_ENCRYPTION_KEYS` in the server environment (local Docker reads the ignored frontend `.env.local`). Use a Fernet key generated with:

```sh
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

The complete bank JSON is encrypted using authenticated Fernet encryption with an editor ID inside the authenticated payload. The key is separate from the database. Missing or invalid configuration fails closed with HTTP 503; no plaintext fallback exists. Never use a NEXT_PUBLIC variable or commit the key. Back it up separately and securely: losing it makes existing bank details unreadable. Database backups contain encrypted bank values but require the key for recovery. The editor's authenticated private API response necessarily contains decrypted values for editing; do not log these bodies.

For key rotation, supply comma-separated keys, newest first; retain older keys to read existing rows. Saving bank details encrypts them using the first key. Remove an old key only after all rows encrypted with it have been re-encrypted. Based on [Fernet documentation](https://cryptography.io/en/latest/fernet/).

## API contracts

All browser calls use internal `/api` routes before the backend.

- `GET /api/v1/editor/account-settings`: private bank details, APC amount and currency.
- `PATCH /api/v1/editor/account-settings`: optional `bank_details`, `apc_amount`, `apc_currency`. Omitted bank details are preserved; null removes them. A supplied bank object replaces all bank fields.
- `PATCH /api/v1/editor/journal/logo?journal_id=ID`: `image_base64` contains raw base64; null removes the logo. Ownership, session, editor code and internal gateway validation apply. PNG/JPEG/WebP up to 2 MB/16 megapixels are decoded and re-encoded as metadata-free PNG, scaled within 800 x 400 pixels. SVG and other active content are rejected.

Upload the logo under **Journal Info**. It is shown in journal and page previews. Website ZIPs contain `assets/journal-logo.png`, referenced on every page; saved deployment versions retain their own copy.

## Database migration

Apply migration `0035` after backup. It adds the `editor_account_settings` table with encrypted bank data and APC values, and nullable `editor_journals.logo_data_url`. Existing account and journal rows are preserved.
