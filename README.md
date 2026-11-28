# School WhatsApp FAQ Assistant: Phase 1

A separate assistant service for KidzCorner schools. Each school has its own WhatsApp
number. Parents ask questions, the assistant answers **only from that school's
approved FAQs**, and anything unknown or urgent goes to school staff.

```
kidzcorner/
├── backend/   Flask + PostgreSQL + OpenAI + Meta WhatsApp Cloud API (the assistant service)
│   ├── app/assistant/    pipeline, AI engines, urgency detection, office hours, fixed templates
│   ├── app/kidzcorner/   KidzCorner client (local stand-in / signed HTTP), mock KidzCorner API
│   ├── app/whatsapp/     Meta Cloud API gateway + simulator gateway, webhook parsing
│   ├── app/routes/       Meta webhook, KidzCorner→assistant API, test-UI admin API
│   ├── docs/kidzcorner-api.md   ← API contract KidzCorner must implement (Phase 2)
│   └── tests/            19 end-to-end tests
└── web/       Next.js + Tailwind test console (school settings, FAQs, inbox, parent simulator, reports)
```

## Run it locally

### 1. Backend (Python virtual environment)

```bash
cd backend
python3 -m venv .venv            # already created
source .venv/bin/activate
pip install -r requirements.txt  # already installed

# edit .env → set DATABASE_URL to your cloud Postgres, e.g.
# DATABASE_URL=postgresql://user:pass@host:5432/dbname?sslmode=require

flask --app wsgi init-db         # create tables
flask --app wsgi seed-demo       # optional: 2 demo schools with FAQs + staff
flask --app wsgi run --port 5001 --debug
```

`.env` already contains freshly generated secrets. Only `DATABASE_URL` is missing.
Run `flask --app wsgi gen-keys` for new ones. **Do not change `ENCRYPTION_KEY` after storing credentials.**

Tests: `python -m pytest -q` (uses in-memory SQLite, no Postgres needed).

### 2. Test UI

```bash
cd web
npm install      # already done
npm run dev      # http://localhost:3000
```

`web/.env.local` holds `BACKEND_URL` and `BACKEND_ADMIN_TOKEN` (same value as the backend's `ADMIN_API_TOKEN`).
The token stays on the Next.js server; the browser only talks to `/api/backend/*`.

## What to try

1. Open a school, then **Parent simulator**. Click the sample messages or type your own.
   The **Decision log** shows what happened (answered, passed to staff, urgent) and why.
2. **WhatsApp inbox**: see the conversation, **Take over chat** (the assistant goes silent for that parent),
   reply as staff, and watch the reply appear in the simulator.
3. Switch **Acting as** to *Hari Karki* (no inbox access). The inbox is refused.
4. **Unanswered**: as the principal, turn "Do you have a swimming pool?" into an FAQ, then ask again.
   It's answered immediately.
5. **Settings**: change office hours to closed. Handoff replies then say when to expect an answer.
6. **Platform credentials**: paste an OpenAI key to switch from the keyword matcher to AI
   (multilingual understanding, follow-ups, real voice-note transcription).

### Mock mode vs OpenAI

| | Mock mode (no key) | OpenAI key set |
|---|---|---|
| FAQ matching | weighted keyword overlap, replies with the FAQ text verbatim | understands phrasing, typos, follow-ups; still restricted to FAQs, and every answer must cite a real FAQ id or it's discarded |
| Language | detects Nepali/Hindi/Spanish for fixed replies; FAQ text stays as written | replies in the parent's language (if enabled for the school) |
| Voice notes | type a "mock transcript" in the simulator | real audio is transcribed (Whisper) |
| Urgency | keyword lists (EN/NE/HI/ES) | keywords **first**, then an AI double-check |

Urgent messages (a sick or injured child, safety, bullying, complaints) never get an AI answer.
They get a fixed acknowledgement and an urgent handoff to staff.

## Going live with real WhatsApp

1. Meta app → WhatsApp product. Put the App secret + a verify token in **Platform credentials**.
2. Expose the backend publicly (e.g. `ngrok http 5001`) and set the webhook to
   `https://<host>/webhooks/whatsapp`, subscribed to `messages`.
3. In the school's **Settings → WhatsApp connection**, enter its phone number ID, WABA ID and access token.
4. Message the school's number from a phone.

Run with gunicorn in production: `gunicorn -w 2 -b 0.0.0.0:5001 wsgi:app`.

## Phase 2: KidzCorner integration

KidzCorner implements the endpoints in [`backend/docs/kidzcorner-api.md`](backend/docs/kidzcorner-api.md),
then set `KIDZCORNER_MODE=http` and `KIDZCORNER_BASE_URL`. Nothing else changes.
To rehearse, point it at the built-in mock: `KIDZCORNER_BASE_URL=http://localhost:5001/mock-kidzcorner`.

### Known Phase 1 limits

* Messages are processed inside the webhook request. Add a queue (RQ/Celery) before high volume.
* Replay-nonce and school caches are in-memory. Use Redis when running several workers.
* Tables are created with `init-db`. Add Alembic migrations before schema changes in production.
* Staff replies more than 24 h after the parent's last message need Meta-approved templates (the API returns 409).
* Urgent alerts are logged and flagged in the inbox. Push/SMS/email alerts belong to KidzCorner.
