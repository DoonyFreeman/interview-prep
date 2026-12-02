# Deployment

Single small host, Docker Compose, one app image behind a Caddy reverse proxy
with automatic TLS. SQLite lives on a named volume; content is baked into the
image and re-seeded on startup.

```
internet ──443──> caddy (TLS, Let's Encrypt) ──> app:8000 (FastAPI: SPA + /api)
                                                    └── volume app-data: SQLite
```

## Prerequisites

- A host (1 small VPS is enough) with **Docker Engine + Compose v2**.
- Ports **80 and 443** open to the internet (HTTP-01/TLS-ALPN challenge + serving).
- **For HTTPS:** either a real domain with A/AAAA record pointing at the host, OR
  a free DuckDNS subdomain (see below) for automatic Let's Encrypt certs without
  owning a domain.

## First deploy

```bash
# 1. Get the code
git clone <repo-url> /opt/interview-prep
cd /opt/interview-prep

# 2. Configure
cp .env.docker.example .env
#    Edit .env and set at least:
#      JWT_SECRET     -> python -c "import secrets; print(secrets.token_urlsafe(48))"
#      GEMINI_API_KEY -> your key (needed for answer grading / hints)
#      DOMAIN         -> e.g. prep.example.com
#      ACME_EMAIL     -> you@example.com

# 3. Launch (base + prod overlay = app + Caddy)
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build

# 4. Verify
docker compose ps                 # app + caddy healthy
curl -fsS https://$DOMAIN/health  # {"status":"ok"}
#    Open https://$DOMAIN in a browser — SPA loads, login works.
```

Caddy provisions and auto-renews the certificate; certs persist in the
`caddy_data` volume, so restarts don't re-issue.

## Free domain: DuckDNS (current setup)

The app lives at `https://iprep.duckdns.org` (free, no domain purchase).

1. Sign in at https://www.duckdns.org (GitHub/Google login).
2. In "sub domain" type `iprep` → **add domain**, then set its **current ip**
   to the host IP (`176.123.168.87`) → **update ip**.
3. Check it resolves: `dig +short iprep.duckdns.org` → the host IP.
4. On the host, in `.env`:
   ```bash
   DOMAIN=iprep.duckdns.org
   REDIRECT_FROM=176.123.168.87.sslip.io   # old address → 301 to the new one (optional)
   ```
5. Restart Caddy (no rebuild): `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d caddy`
   — Caddy issues Let's Encrypt certs for both names within a minute.

The host IP is static, so no DuckDNS updater cron is needed. Another option
without buying a domain is `{IP}.sslip.io` (`DOMAIN=176.123.168.87.sslip.io`).
Moving to an own domain later = edit `DOMAIN` (and `REDIRECT_FROM`) and restart Caddy.

## Updates (CI/CD via GitHub Actions + GHCR)

The image is built **in CI**, not on the host — the small VPS OOMs on a Vite
build. On every push to `master`, `.github/workflows/build.yml` builds the
`linux/amd64` image and pushes it to GHCR
(`ghcr.io/doonyfreeman/interview-prep:{latest,<sha>}`, a private package). The
host only ever **pulls** that image:

```bash
cd /opt/interview-prep
./scripts/deploy.sh
```

`deploy.sh` does: backup DB → `git pull` (configs) → `docker compose pull app` →
`up -d --no-build` → health check. It never builds and never touches the data
volume. Content is re-seeded idempotently on startup; user state on the volume
is untouched.

Private HR rehearsal answers are stored separately under
`data/private-hr/<user-id>.json` on the app volume, with an owner email and
account creation timestamp taken from the existing account record. Provision
through the trusted server shell using a private transfer and atomic replacement.
Use mode 0700 for the directory and 0600 for the file, owned by the app user.
Keep the material out of Git, image layers, CI, public content and logs.
Answers stay on the volume until replaced or removed. To remove access and
delete the stored material, remove that account's file. The standard SQLite
backup and restore do not include these files. After first release, existing
sessions must sign in again to get a token that can read private answers.

The HR screening cheatsheet uses `data/private-hr-cheatsheet/<user-id>.json`
with the same owner fields, permissions, retention and deletion rules. This
file contains `stages` (each with an ID, title and questions) and a `notes`
list. Each question has an ID, priority (`frequent`, `common`, or
`situational`), question, answer, and optional `followUp`. Keep these files
off Git, CI and image layers. The authenticated API serves the material with
`Cache-Control: private, no-store`.

Private technical interview rehearsal notes use the same owner binding and
file permissions under `data/private-interview/<user-id>.json`. The file
contains `owner_email`, `owner_created_at`, and an `answers` map keyed by the
stable IDs in the Python AI interview question bank. The authenticated answers
endpoint serves it to the bound account with `Cache-Control: private, no-store`.
The same private transfer, retention and deletion rules apply.

The technical interview block "По моему резюме" uses
`data/private-interview-resume/<user-id>.json` with the same owner fields and
permissions. Its `cases` list contains the source PDF page, title, priority,
questions and verification notes for each case. Place the source PDF at
`data/private-interview-resume/<user-id>.pdf` and record its SHA-256 in
`pdf_sha256`. Install the PDF first, then atomically replace the manifest.
To refresh existing technical answers, merge the new values by question ID
into the owner's existing `answers` map before replacing the file.

For mentor access, create `data/private-interview-shares/<viewer-id>.json`
on the private volume after confirming the recipient's account. Use the
same transfer and file permissions as for private notes. Set `owner_email`
and `owner_created_at` to the recipient's account values, and
`source_user_id`, `source_email`, and `source_created_at` to the account that
owns the interview materials. The recipient reads the current HR rehearsal
materials, technical interview materials, and personal resume with its PDF
exports. To revoke future reads, remove the grant file.

The account-only agent interview guide uses `data/private-agent-guide/<user-id>.json`
with the same owner fields and a `sections` list. Each section has a heading and
question-answer items. Both the questions and answers are read from this
server-only file.

The personal resume sheet reads `data/private-resume/<user-id>.json` with the
same owner fields and its private sections. For a PDF export, place
`<user-id>.pdf` beside it and set `pdf_sha256` in the owner-bound JSON to the
SHA-256 digest of that PDF. Publish the PDF first and then atomically replace
the JSON. A mismatched pair is unavailable for download. Keep both files off
Git, CI, public assets and logs, with the same permissions and retention
rules as the private interview notes. Generate the PDF offline with
`scripts/build_private_resume_pdf.py` and a private input and output path.

### Private OpenSpec downloads

After deploying the API, confirm the intended account in the app and obtain its
ID, email and creation timestamp through a trusted admin session. Do not use
an editable display name or a GitHub handle to identify the record. An existing
session without an account-bound token must sign in again.

Prepare both PDFs offline in a private directory (0700), using the exact common
PDF from the deployed revision. Preserve the original byte-for-byte. Use a local
virtual environment with `pypdf` for the personal bundle:

```bash
python -I scripts/build_private_openspec_bundle.py \
  --public frontend/public/cheatsheets/cheatsheets-all.pdf \
  --original "$PRIVATE_DIR/original.pdf" --output "$PRIVATE_DIR/personal.pdf"
```

A successful offline build is required before provisioning either file. The
script checks the six original pages and reachable PDF objects, including
nested bookmarks, without opening any links. If validation fails, stop and
leave the currently provisioned files untouched. Hash the exact original
and personal bytes you just checked, before transferring them, and verify
that the staged bytes match those digests before replacing the manifest. The personal PDF must have six more pages than the common PDF and
its OpenSpec bookmark must point to the first added page. Transfer privately to
`data/private-openspec/` on the existing app volume. Both the directory (0700)
and its files (0600) must be owned by the app user. Do not put the files or
manifest into Git, CI, the image, public assets, or logs.

- `<user-id>.pdf`: original PDF; record its SHA-256 as `original_sha256`.
- `<user-id>.bundle.pdf`: personal PDF; record its SHA-256 as `bundle_sha256`.
- `<user-id>.json`: the digest fields above, `common_sha256` from the exact
  deployed common PDF, and the verified `owner_email` and `owner_created_at`
  from the app. Set a digest to null to leave its download unprovisioned.

Stage on the same filesystem, set permissions, atomically rename the prepared
PDFs, then atomically replace the manifest last. The app denies a file with a
missing, malformed or mismatched digest without disabling the other file. When the common PDF changes, the bundle is hidden
until rebuilt and reprovisioned; the original still works. To revoke both
links, move the manifest out of the active path. Already-downloaded copies
cannot be revoked. The SQLite backup does not include these files.

After provisioning, verify both downloads with the owner session, then confirm
that another account sees neither button and cannot download by direct URL.
Verify that the regular common and RAG downloads are unchanged. Do not record
private contents or credentials in smoke-test output.

### One-time setup

**On the host** (so it can pull code + the private image):

```bash
# 1. Read-only GitHub deploy key (for `git pull` of the private repo):
ssh-keygen -t ed25519 -f ~/.ssh/gh_deploy -N "" -C "interview-prep-deploy"
cat ~/.ssh/gh_deploy.pub        # add in GitHub → repo → Settings → Deploy keys (read-only)
cat >> ~/.ssh/config <<'EOF'
Host github.com
  IdentityFile ~/.ssh/gh_deploy
  IdentitiesOnly yes
EOF

# 2. Turn /opt/interview-prep into a git checkout in place (keeps .env, backups/):
cd /opt/interview-prep
git init -q && git remote add origin git@github.com:DoonyFreeman/interview-prep.git
git fetch origin && git reset --hard origin/master
git checkout -B master --track origin/master

# 3. Log in to GHCR to pull the private image (PAT with read:packages scope):
echo "<PAT>" | docker login ghcr.io -u DoonyFreeman --password-stdin
```

**In GitHub** (repo → Settings):
- **Deploy keys:** add `gh_deploy.pub` (read-only).
- **Personal access token** (classic, scope `read:packages`) for the host's
  `docker login` above.

### Continuous deployment (auto-deploy on push) — opt-in

The `deploy` job in the workflow is **skipped** until you enable it:

1. Create a CI SSH key pair; put its **public** key in the host's
   `~/.ssh/authorized_keys`, restricted to only run the deploy:
   `command="/opt/interview-prep/scripts/deploy.sh",no-port-forwarding,no-pty ssh-ed25519 AAAA...`
2. In GitHub → repo → Settings:
   - Secret `DEPLOY_SSH_KEY` = the CI **private** key.
   - Variables: `CD_ENABLED=true`, `DEPLOY_HOST=176.123.168.87`, `DEPLOY_USER=root`.
   - (Optional) Environment `production` with a required reviewer → deploys wait
     for your approval in the Actions tab.

With that set, `git push` → CI builds the image → SSHes the host → `deploy.sh`.
The forced-command key can trigger a deploy of the current `master` and provision
assistant settings through the deploy script.

### Production study assistant

On a host with Python 3, `deploy.sh` accepts assistant settings on standard input
through the existing forced SSH command. Set the production environment variable
`DEPLOY_KNOWN_HOSTS` to the host's verified SSH host key entry before creating the
production environment secret `ASSISTANT_PROVISION`. The secret is a single
base64-encoded JSON object with string fields `credentials`, `scope`, `model`,
and `ca_pem`. The latter holds the contents of the public GigaChat CA certificate
bundle. CI appends the line terminator and sends the payload over SSH with the
build revision and image digest. The server checks both before accepting the
payload.

The deployment writes a private configuration under `.assistant/`, attaches it
only to the app service, and runs a synthetic assistant question against a public
lesson. The success log confirms that the live app answered and cited the lesson.
If this deployment fails, the script restores the previous assistant settings.
Remove the temporary `ASSISTANT_PROVISION` secret after that check passes. Later
CI deployments reuse the saved settings and verify the build pin before attaching
them. Provision a fresh payload to rotate the key or CA. CI runs the host deploy
with empty stdin before provisioning so the server has the updated script. After
a database restore, run the pinned CI deployment to reattach assistant settings.

## Backups

**Automatic backups are off.** This is a portfolio project — losing the SQLite
file costs a re-register, not a business. Nothing runs on cron; take a snapshot
by hand when you actually care:

```bash
scripts/backup.sh                 # one-off snapshot into ./backups/ (host-local)
```

> **Never push a snapshot to this repo.** The repo is **public** and the dump
> contains user emails + bcrypt password hashes. An earlier `backup-offsite.sh`
> force-pushed snapshots to an orphan `backups` branch (that script is removed
> and the branch deleted). If you ever want offsite copies, use a **private**
> bucket (S3/R2) or a private repo — and encrypt the dump (`age`/`gpg`) first.

### Restore

From a local snapshot:

```bash
scripts/restore.sh backups/app-YYYYMMDD-HHMMSS.db
```

It stops the app, replaces the DB on the volume (clearing stale WAL sidecars),
and restarts. Re-seeds content automatically; user state comes from the snapshot.

## Operations

- **Logs:** `docker compose logs -f app` / `... logs -f caddy`
- **Restart:** `docker compose -f docker-compose.yml -f docker-compose.prod.yml restart`
- **Stop:** `... down` (keeps volumes) — data and certs survive.
- **Restart policy:** both services are `restart: unless-stopped` (survive reboot
  once the Docker daemon starts on boot — ensure `systemctl enable docker`).
- **Healthchecks:** app probes `/health`; Caddy probes its own `:80`.

## Local TLS test (no real domain)

To exercise the proxy + HTTPS path locally before going live:

1. In `.env`: `DOMAIN=localhost`.
2. In `Caddyfile`: uncomment `tls internal`.
3. `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build`
4. `curl -k https://localhost/health` → `{"status":"ok"}`.

Public Let's Encrypt issuance can only be verified on the real host with the real
domain and open 80/443 — it is not part of the local checks.

## Security notes

- The app port is bound to `127.0.0.1:8000` (base compose), so it is never
  exposed publicly; only Caddy faces the internet.
- Keep `.env` off version control (it is git-ignored). Rotate `JWT_SECRET` only
  when you intend to invalidate all existing sessions.
