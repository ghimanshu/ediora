# Deploy JournalSetu on a Hostinger VPS

This repository includes everything needed to run the frontend, backend API, PostgreSQL, article email worker, DOI worker and Caddy HTTPS proxy together. The browser talks only to the frontend's internal API; the backend and database are private to the Docker network. The API applies database migrations when it starts.

The instructions below target **Ubuntu 24.04 on a Hostinger VPS**, with Docker Engine, the Docker Compose plugin, Git and PowerShell 7 installed. Hostinger's browser terminal normally opens a Linux shell, not PowerShell; install [PowerShell for Ubuntu](https://learn.microsoft.com/en-us/powershell/scripting/install/install-ubuntu) and run `pwsh` before using the PowerShell commands at the end. Install Docker and its Compose plugin using the [official Docker Ubuntu instructions](https://docs.docker.com/engine/install/ubuntu/). Use an account permitted to run Docker commands, or start PowerShell with `sudo pwsh`; Docker access grants administrative privileges on the VPS.

## connect to host
ssh root@200.97.179.5

## Before deployment

1. In Hostinger hPanel, obtain the VPS public IPv4 address. Point your domain's A record to that address. Remove an incorrect AAAA record or point it to the VPS's configured IPv6 address.
2. Allow inbound TCP ports **80 and 443** for HTTPS, plus your SSH port in the Hostinger firewall. Keep SSH accessible while changing rules. Ports 3000, 8000 and 5432 do not need to be public. Ensure no other process already occupies ports 80 or 443.
3. Obtain a real SMTP service with a verified sender address and STARTTLS credentials (typically port 587). This application sends registration and workflow emails; it cannot send them without an SMTP service. Prepare the SMTP host, port, username, password, sender address and contact notification address.
4. Choose the super admin email and a strong password of 12–128 characters. On first run the script asks for these values, the public domain, and the SMTP details. Password input is hidden. The script generates database, gateway and bank-encryption keys automatically and creates `.env.production` with restricted permissions; you do not need to create an environment file manually.
5. The `prod` branch must be pushed to your Git remote before the VPS can clone it. If the repository is private, configure Git authentication on the VPS. The checkout must contain `edora-frontend` and `edora-backend` as sibling directories.

The script preserves `.env.production` on subsequent runs and does not reset credentials or encryption keys. Back up that file securely, particularly `BANK_ENCRYPTION_KEYS`: losing it can make bank details unreadable. The initial admin seed does not update an existing account's password. To change settings later, update the protected file and rerun the deployment command; changing the database password in the file alone does not change the password in an existing PostgreSQL volume. Configure a Zenodo token and the appropriate environment before enabling DOI processing. The initial provider environment is `sandbox` and its token is empty.

Caddy obtains and renews certificates automatically when DNS points to the VPS and ports 80 and 443 are reachable. It stores certificates in persistent Docker volumes. See [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https/) and [Hostinger VPS firewall guidance](https://www.hostinger.com/support/4805502-how-to-set-up-a-firewall-at-vps/).

## After deployment

Open your configured `https://` domain, verify that the certificate is valid, sign in as the super admin, and confirm that a registration email is delivered. Inspect container status and logs with the commands below if anything fails. Caddy and application data use persistent Docker volumes; `docker compose down` preserves them, while `down -v` deletes them.

Back up PostgreSQL regularly to protected storage outside the VPS, together with a separate secure backup of `.env.production`; test restores on a separate database. Before updating, review migrations and back up the database. The application applies migrations automatically on API startup. To update, pull the intended `prod` revision and rerun `deploy.ps1`; it rebuilds the services and preserves the configuration and database.

## Deploy the Gbless Academy journal landing page

The static landing page and its Dockerfile are in the repository-root `priyanka_gbless` folder, separate from the frontend application. The following commands build it as an Nginx container and publish it on host port **8081**, leaving the main site's ports unchanged. Run them from the repository root on the VPS:

```powershell
Set-Location /path/to/ediora
docker build -t gbless-academy-journal:latest ./priyanka_gbless
docker run -d --name gbless-academy-journal --restart unless-stopped -p 8081:80 gbless-academy-journal:latest
```

Allow inbound TCP port **8081** in the VPS firewall to make the page publicly reachable. It will be available at `http://<VPS-IP>:8081/`. To serve it over HTTPS or through a domain, configure a reverse proxy separately.

To deploy a later version, pull the updated repository and recreate the container:

```powershell
Set-Location /path/to/ediora
cd ediora
git pull --ff-only origin prod
docker build -t gbless-academy-journal:latest ./priyanka_gbless
docker rm -f gbless-academy-journal
docker run -d --name gbless-academy-journal --restart unless-stopped -p 8081:80 gbless-academy-journal:latest
```

## Commands to run in the VPS PowerShell terminal

Start from a directory where you want the checkout. Replace the repository URL if you use a different remote. The clone needs the latest `prod` branch containing these files.


```powershell
apt-get update
apt-get install -y wget apt-transport-https software-properties-common
. /etc/os-release
wget -q "https://packages.microsoft.com/config/ubuntu/$VERSION_ID/packages-microsoft-prod.deb"
dpkg -i packages-microsoft-prod.deb
apt-get update
apt-get install -y powershell

```powershell
git clone --branch prod https://github.com/ghimanshu/ediora.git
Set-Location ./ediora/edora-frontend
# Run once on first deployment, and again to rebuild after an update.
pwsh -File ./deploy.ps1
```

```powershell
# Check service status and recent logs.
docker compose --env-file .env.production ps
docker compose --env-file .env.production logs --tail 100 frontend api doi-worker article-mail-worker caddy
```

```powershell
# Update an existing checkout after backing up the database and configuration.
ssh root@200.97.179.5
cd /path/to/ediora
git pull --ff-only origin prod
cd ./edora-frontend
pwsh -File ./deploy.ps1
```

Store the backup securely off the VPS. Treat the backup and `.env.production` as sensitive.

```powershell
# Create a database backup without exposing it publicly.
docker compose --env-file .env.production exec -T db pg_dump -U edora -d edora -Fc -f /tmp/journalsetu.dump
docker compose --env-file .env.production cp db:/tmp/journalsetu.dump ./journalsetu-backup.dump
docker compose --env-file .env.production exec -T db rm /tmp/journalsetu.dump
```
