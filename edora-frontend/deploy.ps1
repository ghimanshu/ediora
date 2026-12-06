$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not $IsLinux) { throw 'Run this script with PowerShell 7 on the Ubuntu VPS.' }
if (-not (Test-Path '../edora-backend/Dockerfile')) { throw 'Expected the backend at ../edora-backend.' }
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Install Docker Engine and the Compose plugin first.' }
function Invoke-Compose {
    & docker compose --env-file .env.production @args
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed (exit $LASTEXITCODE)." }
}
function Secret([string]$prompt) {
    $secure = Read-Host $prompt -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }
}
function Random-Hex([int]$size) { return [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes($size)).ToLowerInvariant() }
function Env-Line([string]$key, [string]$value) {
    if ($value -match '[\r\n]') { throw "Newlines are not supported in $key." }
    return $key + "='" + $value.Replace("'", "\'") + "'"
}
if (-not (Test-Path -LiteralPath '.env.production')) {
    $domain = (Read-Host 'Public domain (example: journal.example.com)').Trim().ToLowerInvariant()
    if ($domain -notmatch '^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$') { throw 'Enter a valid public domain without https:// or a port.' }
    $admin = (Read-Host 'Super admin email').Trim()
    if ($admin -notmatch '^[^\s@]+@[^\s@]+\.[^\s@]+$') { throw 'Enter a valid super admin email.' }
    $adminPassword = Secret 'Super admin password (12 to 128 characters)'
    if ($adminPassword.Length -lt 12 -or $adminPassword.Length -gt 128) { throw 'Super admin password must have 12 to 128 characters.' }
    $smtpHost = (Read-Host 'SMTP server hostname').Trim()
    $smtpPort = (Read-Host 'SMTP port (587 for STARTTLS)').Trim()
    $smtpUser = (Read-Host 'SMTP username').Trim()
    $smtpPassword = Secret 'SMTP password'
    $sender = (Read-Host 'Verified sender email').Trim()
    $contact = (Read-Host 'Contact notification email').Trim()
    if (-not $smtpHost -or $smtpPort -notmatch '^\d+$' -or [int]$smtpPort -lt 1 -or [int]$smtpPort -gt 65535 -or -not $smtpUser -or -not $smtpPassword -or $sender -notmatch '^[^\s@]+@[^\s@]+\.[^\s@]+$' -or $contact -notmatch '^[^\s@]+@[^\s@]+\.[^\s@]+$') { throw 'Valid SMTP details, sender, and contact email are required.' }
    $fernet = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).Replace('+','-').Replace('/','_')
    $settings = [ordered]@{ SITE_DOMAIN=$domain; POSTGRES_PASSWORD=(Random-Hex 24); INTERNAL_API_KEY=(Random-Hex 32); BANK_ENCRYPTION_KEYS=$fernet; SUPER_ADMIN_EMAIL=$admin; SUPER_ADMIN_PASSWORD=$adminPassword; SMTP_HOST=$smtpHost; SMTP_PORT=$smtpPort; SMTP_USERNAME=$smtpUser; SMTP_PASSWORD=$smtpPassword; SMTP_STARTTLS='true'; SMTP_SSL='false'; EMAIL_FROM=$sender; CONTACT_TO=$contact; ZENODO_ENVIRONMENT='sandbox'; ZENODO_TOKEN='' }
    $lines = foreach ($entry in $settings.GetEnumerator()) { Env-Line $entry.Key $entry.Value }
    [IO.File]::WriteAllLines((Join-Path $PSScriptRoot '.env.production'), [string[]]$lines, [Text.UTF8Encoding]::new($false))
    & chmod 600 .env.production
    if ($LASTEXITCODE -ne 0) { throw 'Could not secure .env.production.' }
    Write-Host 'Generated .env.production. Back it up securely, especially BANK_ENCRYPTION_KEYS.'
}
Invoke-Compose config -q
Invoke-Compose up -d --build --wait --wait-timeout 300
Invoke-Compose exec -T api python -m app.seed_admin
Invoke-Compose ps
Write-Host 'Deployment started. HTTPS certificates require correct DNS and reachable ports 80 and 443.'
