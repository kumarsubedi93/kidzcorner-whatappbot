# Server configuration

How the School WhatsApp Assistant runs in production, and what protects it.
No secret values are stored in this file or in the repository.

| | |
| --- | --- |
| Frontend (demo) | https://kidzcorner.spokemate.com |
| Backend | https://kidzcornerback.spokemate.com (health: `/healthz`) |
| Server | DigitalOcean droplet `157.245.226.1`, Ubuntu 24.04 LTS, 1 vCPU, 2 GB RAM + 2 GB swap |
| Database | DigitalOcean Managed PostgreSQL (same as local), TLS `verify-full` |
| App directory | `/var/www/kidzcorner/{backend,web}`, owned by `kidzbot:www-data` |

```
                    Internet (HTTPS only, HTTP -> 301)
                                 |
                    nginx  (TLS, rate limits, headers)
            +--------------------+---------------------+
   kidzcorner.spokemate.com            kidzcornerback.spokemate.com
            |                                    |
   upstream kidzcorner_web             upstream kidzcorner_api
    least_conn                          least_conn
    127.0.0.1:3001  127.0.0.1:3002      127.0.0.1:5001  127.0.0.1:5002
    (Next.js)       (Next.js)           (gunicorn)      (gunicorn)
            |                                    ^
            +--- signed requests --> 127.0.0.1:8080 (internal LB, localhost only)
                                                 |
                                   Redis (127.0.0.1:6379)   Managed PostgreSQL (TLS)
```

---

## 1. Backend security

### 1.1 Signed admin API (key id + secret key)

The web app's server talks to the backend's admin API (`/api/admin/*`). Every request is signed with
**HMAC-SHA256** using a key pair that only the two servers know:

| Backend `.env` | Web `.env.production` | Purpose |
| --- | --- | --- |
| `ADMIN_KEY_ID` | `BACKEND_KEY_ID` | Identifies the caller (`kcweb_…`) |
| `ADMIN_SECRET_KEY` | `BACKEND_SECRET_KEY` | Signs each request (64 random characters) |

Headers sent on each request:

| Header | Content |
| --- | --- |
| `X-KC-Key-Id` | the key id |
| `X-KC-Timestamp` | Unix time of the request |
| `X-KC-Nonce` | 32 random hex characters, single use |
| `X-KC-Signature` | `sha256=` HMAC of `timestamp \n nonce \n METHOD \n path?query \n sha256(body)` |

The backend (`backend/app/security.py`, `require_admin_token`) rejects with `401`:

- an unknown key id;
- a missing or wrong signature (compared in constant time);
- a timestamp older or newer than `SIGNATURE_MAX_AGE_SECONDS` (300 s);
- a nonce it has seen before (**replay protection**, stored in Redis so both backend instances share it);
- any request that tampers with the method, path, query or body, since all of them are signed.

When `ADMIN_SECRET_KEY` is set, the old `Authorization: Bearer` token is **refused**. Local development
without the key pair still falls back to `ADMIN_API_TOKEN`.

The secret never reaches the browser: the browser calls `/api/backend/*` on the web app, and the Next.js
server (`web/src/app/api/backend/[...path]/route.ts`) signs and forwards the call.

### 1.2 Admin API is not public

The admin API is only reachable from the server itself:

- the web app calls the backend through nginx on `127.0.0.1:8080`, which listens on localhost only;
- on the public backend domain, `/api/admin/*` and `/mock-kidzcorner/*` return `404` from nginx.

The public backend surface is only:

| Path | Protection |
| --- | --- |
| `/webhooks/whatsapp` | Meta `X-Hub-Signature-256` verified with the Meta app secret (`ALLOW_UNSIGNED_WEBHOOKS=false`); GET verification uses `META_VERIFY_TOKEN` |
| `/api/v1/kidzcorner/*` | HMAC-signed by KidzCorner (`KC_TO_ASSISTANT_SECRET`), same scheme and replay protection as 1.1 |
| `/healthz` | Returns `{"ok": true}` only |

Calls from the assistant to KidzCorner are signed the same way with `ASSISTANT_TO_KC_SECRET` (one secret per direction).

### 1.3 Rate limiting (three layers)

| Layer | Where | Limit per client IP | Over the limit |
| --- | --- | --- | --- |
| nginx | frontend pages | 20 req/s, burst 60 | `429` |
| nginx | frontend `/api/*` | 10 req/s, burst 30 | `429` |
| nginx | backend (general) | 10 req/s, burst 20 | `429` |
| nginx | backend `/webhooks/` | 30 req/s, burst 60 | `429` |
| nginx | both domains | 40 open connections | `429` |
| Flask-Limiter | backend, all routes | `RATELIMIT_DEFAULT` = 300 per minute | `429` + `Retry-After` |
| Flask-Limiter | backend webhook | `RATELIMIT_WEBHOOK` = 600 per minute | `429` |
| Next.js middleware | web `/api/*` | `RATE_LIMIT_PER_MINUTE` = 120 per minute, per instance | `429` + `Retry-After` |

Flask-Limiter keeps its counters in Redis, so the limit covers both backend instances together.
`/healthz` is exempt from the Flask limit (nginx still limits it).

**Real client IP.** nginx sets `X-Real-IP` and `X-Forwarded-For`. The backend trusts exactly one proxy
(`TRUSTED_PROXIES=1`, Werkzeug `ProxyFix`), so a client cannot spoof its IP by sending its own
`X-Forwarded-For`. The web app forwards the visitor's IP to the backend so backend limits apply per visitor,
not per web server.

### 1.4 Data protection

- **Encryption at rest:** WhatsApp access tokens, the OpenAI key and the Meta app secret saved through the UI are
  encrypted in the database with Fernet (`ENCRYPTION_KEY`). Never change this key after go-live, or stored values
  can no longer be decrypted.
- **Database in transit:** PostgreSQL over TLS with `DB_SSLMODE=verify-full` against the provider's CA
  certificate (`backend/certs/messaging-bot-postgres.crt` on the server; not in git).
- **Database access:** add the droplet to the database's **Trusted Sources** in DigitalOcean.
- **Secrets on disk:** `backend/.env` and `web/.env.production` are `chmod 600`, owned by `kidzbot`, and excluded
  from git by `.gitignore`.
- **Secrets in UI responses:** keys are returned masked (for example `sk-…abcd`), never in full.

### 1.5 Process isolation

The four app processes run under systemd as the unprivileged user `kidzbot`, bound to `127.0.0.1` only, with
`NoNewPrivileges=true`, `PrivateTmp=true` and `ProtectSystem=full`. Each restarts on failure (`Restart=always`).

---

## 2. HTTPS and headers

- Let's Encrypt certificates for both domains (`certbot --nginx`), renewed automatically by `certbot.timer`
  (dry run passed). No email was registered with Let's Encrypt.
- HTTP redirects to HTTPS (`301`).
- Headers on both domains: `Strict-Transport-Security: max-age=31536000`, `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`; frontend also `Referrer-Policy: strict-origin-when-cross-origin`.
- `server_tokens off` hides the nginx version.

---

## 3. Server access

| Item | Setting |
| --- | --- |
| Deploy user | `kidzbot`, member of `sudo` and `www-data`; sudo asks for its password |
| SSH | Key login only (`PasswordAuthentication no`); key: `~/.ssh/id_rsa` |
| Root SSH | Disabled (`PermitRootLogin no`); root cannot log in over SSH at all |
| Allowed SSH users | `kidzbot` only (`AllowUsers kidzbot`), 3 attempts per connection, 30 s login grace |
| SSH config | `/etc/ssh/sshd_config.d/01-kidzcorner-hardening.conf` (loaded first, so it wins) |
| Firewall (ufw) | Allows only OpenSSH (22), HTTP (80), HTTPS (443) |
| fail2ban | On, default `sshd` jail (bans IPs after repeated failed logins) |
| Redis | Bound to localhost, not reachable from outside |

Connect: `ssh -i ~/.ssh/id_rsa kidzbot@157.245.226.1`

---

## 4. Files on the server

| Path | What |
| --- | --- |
| `/etc/nginx/conf.d/kidzcorner-common.conf` | Rate-limit zones, upstreams (load balancer) |
| `/etc/nginx/sites-available/kidzcorner` | Server blocks: frontend, backend, internal `:8080` (TLS lines added by certbot) |
| `/etc/nginx/snippets/kidzcorner-proxy.conf` | Shared proxy headers and failover |
| `/etc/systemd/system/kidzcorner-api@.service` | gunicorn, 2 workers x 4 threads, instance = port |
| `/etc/systemd/system/kidzcorner-web@.service` | `next start`, instance = port |
| `/var/www/kidzcorner/backend/.env` | Backend config and secrets (see `backend/.env.example`) |
| `/var/www/kidzcorner/web/.env.production` | Web config and secrets (see `web/.env.example`) |

---

## 5. Operations

```bash
# status / logs
sudo systemctl status 'kidzcorner-*'
sudo journalctl -u kidzcorner-api@5001 -f
sudo tail -f /var/log/nginx/access.log /var/log/nginx/error.log

# restart everything
sudo systemctl restart kidzcorner-api@5001 kidzcorner-api@5002 kidzcorner-web@3001 kidzcorner-web@3002
```

**Redeploy** (from your machine, then on the server):

```bash
rsync -az --delete -e "ssh -i ~/.ssh/id_rsa" \
  --exclude .venv --exclude node_modules --exclude .next --exclude '.env*' --exclude .git \
  --exclude .hallmark --exclude __pycache__ --exclude .pytest_cache --exclude certs \
  backend web kidzbot@157.245.226.1:/var/www/kidzcorner/

ssh -i ~/.ssh/id_rsa kidzbot@157.245.226.1
cd /var/www/kidzcorner/backend && .venv/bin/pip install -r requirements.txt
cd /var/www/kidzcorner/web && npm ci && NODE_OPTIONS=--max-old-space-size=1536 npm run build
sudo systemctl restart kidzcorner-api@5001 kidzcorner-api@5002 kidzcorner-web@3001 kidzcorner-web@3002
```

Restarting one instance at a time keeps the site up: nginx sends traffic to the other one meanwhile.

**Rotate the admin key pair:** generate new values (`flask --app wsgi gen-keys` prints `ADMIN_KEY_ID` and
`ADMIN_SECRET_KEY`), put the same pair in `backend/.env` (`ADMIN_*`) and `web/.env.production` (`BACKEND_*`),
then restart all four services.

**Scale out:** add an instance (`sudo systemctl enable --now kidzcorner-api@5003`) and a matching `server` line in
the upstream in `kidzcorner-common.conf`, then `sudo nginx -t && sudo systemctl reload nginx`.
