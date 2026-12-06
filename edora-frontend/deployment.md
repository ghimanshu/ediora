# Deploy JournalSetu on a Hostinger VPS

This guide deploys the Next.js frontend and FastAPI backend on one Ubuntu VPS using Docker Compose, PostgreSQL and Caddy. Caddy provides HTTPS; the browser calls the frontend's internal API, which forwards requests to the backend over the private Docker network.

The existing backend `compose.yaml` is intended for local development. This guide creates a separate production configuration without changing it. Replace `journal.example.com` and repository placeholders with your own values.

## 1. Prepare the VPS and domain

1. In Hostinger hPanel, set up an Ubuntu VPS and note its public IPv4 address. This guide assumes Ubuntu 24.04 and SSH access.
2. In your domain's DNS zone, add an **A** record for your chosen host (for example, `journal`) pointing to the VPS IPv4 address. Remove any incorrect AAAA record or point it to the VPS's correctly configured IPv6 address.
3. In the Hostinger VPS firewall, allow TCP ports **22**, **80** and **443**. Restrict SSH to your own IP when practical. Do not expose ports 3000, 5432 or 8000 publicly. If you use a different SSH port, allow it before applying firewall changes.
4. Connect from your computer:

   ```sh
   ssh YOUR_USER@YOUR_VPS_IP
   ```

   Commands below assume that this account has `sudo` access. Keep another SSH session open when changing firewall rules.

Hostinger references: [VPS dashboard](https://www.hostinger.com/support/5726606-how-to-use-the-vps-dashboard-in-hostinger/) and [VPS firewall](https://www.hostinger.com/support/4805502-how-to-set-up-a-firewall-at-vps/).

## 2. Install Docker and Caddy

Install Docker Engine and the Compose plugin using the [official Ubuntu instructions](https://docs.docker.com/engine/install/ubuntu/). Verify:

```sh
sudo docker --version
sudo docker compose version
```

Install Caddy as a system service using its [official Ubuntu/Debian installation instructions](https://caddyserver.com/docs/install#debian-ubuntu-raspbian). Caddy will request and renew an HTTPS certificate after DNS points to the VPS and ports 80 and 443 are reachable.

## 3. Put both projects on the VPS

Place the frontend and backend as siblings. For example, transfer a checkout or clone your repository using your own repository URL and credentials:

```text
/opt/myapp/
  edora-frontend/
  edora-backend/
```

The backend directory must contain its existing `Dockerfile`, `requirements-lock.txt`, migrations and `app` directory. The frontend must contain `package.json` and `package-lock.json`. The commands below assume this layout:

```sh
cd /opt/myapp/edora-frontend
```

Ensure the user running Docker can read both directories. Do not put secrets in a Git repository.

## 4. Create the production environment file

Copy the backend example, restrict its permissions, and edit it:

```sh
cp ../edora-backend/.env.example ../edora-backend/.env
chmod 600 ../edora-backend/.env
nano ../edora-backend/.env
```

Set at least the following values in that file. Use actual secrets, not these examples:

```dotenv
POSTGRES_PASSWORD=replacewithalongrandomalphanumericpassword
INTERNAL_API_KEY=replace-with-a-long-random-server-only-key
SUPER_ADMIN_EMAIL=admin@example.com
SUPER_ADMIN_PASSWORD=replace-with-a-unique-strong-password
BANK_ENCRYPTION_KEYS=replace-with-a-persistent-fernet-key
APP_ORIGIN=https://journal.example.com
FRONTEND_URL=https://journal.example.com
COOKIE_SECURE=true
SMTP_HOST=your-smtp-host
SMTP_PORT=587
SMTP_USERNAME=your-smtp-username
SMTP_PASSWORD=your-smtp-password
SMTP_STARTTLS=true
SMTP_SSL=false
EMAIL_FROM=your-verified-sender@example.com
CONTACT_TO=your-contact-address@example.com
ZENODO_ENVIRONMENT=sandbox
ZENODO_TOKEN=
```

Replace existing entries instead of duplicating them. Generate independent random values, for example `openssl rand -hex 32` for `INTERNAL_API_KEY` and `openssl rand -hex 24` for `POSTGRES_PASSWORD`. Use only letters and digits in the database password because it is placed in a database URL below. To generate the Fernet key, run this after the containers start, then add its output to the environment file and recreate the services:

```sh
sudo docker compose --env-file ../edora-backend/.env -f compose.production.yaml exec api python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

Keep the Fernet key and database credentials backed up securely: changing or losing the key can make saved bank details unreadable. Configure real SMTP and a verified sender; the development Mailpit service is not included in this production setup. Keep Zenodo credentials server-side and select the correct environment only when the administrator is ready to use it. `APP_ORIGIN` must exactly match the browser URL, including any nonstandard port.

## 5. Create the frontend Dockerfile

In `/opt/myapp/edora-frontend`, create `Dockerfile.production`:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
COPY --from=build --chown=node:node /app .
USER node
EXPOSE 3000
CMD ["npm", "start"]
```

The existing frontend `.dockerignore` excludes `.env`, `.env.local`, `node_modules`, `.next` and Git data from the build context. Verify it also excludes any other secret files you place in the frontend directory.

## 6. Create the production Compose file

Create `compose.production.yaml` in the frontend directory:

```yaml
services:
  db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_DB: edora
      POSTGRES_USER: edora
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD}
    volumes:
      - edora_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U edora -d edora"]
      interval: 5s
      timeout: 3s
      retries: 20

  api: &backend
    build:
      context: ../edora-backend
    restart: unless-stopped
    env_file:
      - ../edora-backend/.env
    environment:
      DATABASE_URL: postgresql+psycopg://edora:${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD}@db:5432/edora
      FRONTEND_URL: ${APP_ORIGIN:?Set APP_ORIGIN}
      INTERNAL_API_KEY: ${INTERNAL_API_KEY:?Set INTERNAL_API_KEY}
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"]
      interval: 10s
      timeout: 5s
      retries: 12
      start_period: 30s

  doi-worker:
    <<: *backend
    command: ["python", "-m", "app.zenodo_worker"]
    healthcheck:
      disable: true
    depends_on:
      api:
        condition: service_healthy

  article-mail-worker:
    <<: *backend
    command: ["python", "-m", "app.article_mail_worker"]
    healthcheck:
      disable: true
    depends_on:
      api:
        condition: service_healthy

  frontend:
    build:
      context: .
      dockerfile: Dockerfile.production
    restart: unless-stopped
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      BACKEND_URL: http://api:8000
      APP_ORIGIN: ${APP_ORIGIN:?Set APP_ORIGIN}
      COOKIE_SECURE: "true"
      INTERNAL_API_KEY: ${INTERNAL_API_KEY:?Set INTERNAL_API_KEY}
    depends_on:
      api:
        condition: service_healthy

volumes:
  edora_data:
```

The API image runs migrations before starting. Both workers wait for the API health check. The database and API have no published host ports. The frontend listens on the VPS loopback interface only.

## 7. Configure HTTPS and start the application

First make sure DNS points to the VPS. Edit `/etc/caddy/Caddyfile`:

```caddyfile
journal.example.com {
    reverse_proxy 127.0.0.1:3000
}
```

Replace the hostname with the same hostname used in `APP_ORIGIN`. Validate and reload Caddy:

```sh
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl enable --now caddy
sudo systemctl reload caddy
```

From `/opt/myapp/edora-frontend`, validate the Compose configuration without printing secrets, then build and start:

```sh
sudo docker compose --env-file ../edora-backend/.env -f compose.production.yaml config -q
sudo docker compose --env-file ../edora-backend/.env -f compose.production.yaml up -d --build
sudo docker compose --env-file ../edora-backend/.env -f compose.production.yaml ps
```

If the Fernet key is still a placeholder, generate it now as described in step 4, update the backend `.env`, and run `up -d` again to recreate services with the new environment. Never replace an already-used key without a key-rotation plan.

## 8. Create the first super administrator

After the API is healthy, run:

```sh
sudo docker compose --env-file ../edora-backend/.env -f compose.production.yaml exec api python -m app.seed_admin
```

The configured email and password from step 4 are used. The command does not overwrite an existing account. Visit `https://journal.example.com` and sign in. Confirm that the certificate is valid, the admin page opens, registration emails arrive, and the article and DOI workflows function with the configured provider.

The frontend server also calls its own internal API using `APP_ORIGIN`, so the VPS and containers must be able to resolve and reach the public HTTPS domain. If authentication or journal pages fail despite a healthy API, check DNS, Caddy and network access to that hostname from the frontend container.

## 9. Operate and update

Useful commands, run in the frontend directory:

```sh
sudo docker compose --env-file ../edora-backend/.env -f compose.production.yaml ps
sudo docker compose --env-file ../edora-backend/.env -f compose.production.yaml logs --tail=100 api frontend doi-worker article-mail-worker
sudo docker compose --env-file ../edora-backend/.env -f compose.production.yaml up -d --build
sudo docker compose --env-file ../edora-backend/.env -f compose.production.yaml down
```

For an update, back up the database and secrets first, update both project checkouts to the intended versions, and run `up -d --build`. The API applies migrations at startup; review migration and release notes before upgrading. `down` stops containers but retains the named PostgreSQL volume. **Do not use `down -v` unless you intentionally want to delete the database.**

Back up PostgreSQL regularly to encrypted storage outside the VPS. For example, from the frontend directory:

```sh
sudo docker compose --env-file ../edora-backend/.env -f compose.production.yaml exec -T db pg_dump -U edora -d edora -Fc > journalsetu-backup.dump
```

Protect and transfer the backup securely; test restoring it to a separate database. Back up the backend `.env` and Fernet keys separately in a secure secret store. A database dump alone does not preserve those keys.

## Troubleshooting

- **Certificate not issued:** check the domain's A/AAAA records, Caddy logs (`sudo journalctl -u caddy -n 100`) and external access to ports 80 and 443.
- **502 from Caddy:** check `docker compose ... ps` and frontend/API logs. The first image build and migrations can take time.
- **Login or form requests fail:** check that `APP_ORIGIN` exactly matches the browser's HTTPS URL and that the same `INTERNAL_API_KEY` reaches both services.
- **Emails not delivered:** inspect `article-mail-worker` and API logs, and confirm the SMTP provider, credentials, sender verification and network access.
- **DOI processing fails:** inspect `doi-worker` logs and verify the configured Zenodo environment and credentials.

References: [Docker Engine for Ubuntu](https://docs.docker.com/engine/install/ubuntu/), [Docker Compose](https://docs.docker.com/compose/install/), and [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https).

