# KidzCorner ↔ WhatsApp Assistant API contract (v1)

KidzCorner stays the source of truth for schools, settings, FAQs, staff and
conversations. The assistant is a separate service that handles messaging and AI.
They talk over **HTTPS + HMAC-signed requests** in both directions.

```
 Parent ──WhatsApp──► Meta Cloud API ──webhook──► Assistant ──signed HTTPS──► KidzCorner
 Parent ◄─WhatsApp─── Meta Cloud API ◄─────────── Assistant ◄──signed HTTPS── KidzCorner (staff reply, events)
```

A working mock of the KidzCorner side is built in at
`http://localhost:5001/mock-kidzcorner/api/assistant/v1` (see `app/kidzcorner/mock_api.py`).
Run the assistant with `KIDZCORNER_MODE=http` and `KIDZCORNER_BASE_URL=http://localhost:5001/mock-kidzcorner` to test the contract end to end.

---

## 1. Request signing (both directions)

Each direction has its own secret:

| Direction | Secret |
|---|---|
| Assistant → KidzCorner | `ASSISTANT_TO_KC_SECRET` |
| KidzCorner → Assistant | `KC_TO_ASSISTANT_SECRET` |

Headers on every request:

| Header | Value |
|---|---|
| `X-KC-Key-Id` | caller id (`assistant` / `kidzcorner`), allows key rotation |
| `X-KC-Timestamp` | Unix seconds. Rejected if more than 300 s off |
| `X-KC-Nonce` | random 32 hex chars, single use (replay protection) |
| `X-KC-Signature` | `sha256=` + hex HMAC-SHA256(secret, canonical) |

```
canonical = timestamp + "\n" + nonce + "\n" + METHOD + "\n" + path_with_query + "\n" + hex(sha256(raw_body))
```

`path_with_query` is the full path the server sees, e.g. `/api/assistant/v1/schools/lookup?phone_number_id=123`.
A reference implementation is in `app/security.py` (`sign`, `verify_signed_request`).
In production, also restrict by network (private network / IP allow-list) and consider mutual TLS.

---

## 2. Endpoints KidzCorner must expose (the assistant calls these)

Base: `{KIDZCORNER_BASE_URL}/api/assistant/v1`

### `GET /schools/lookup?phone_number_id={id}`
Find a school by its WhatsApp `phone_number_id` (sent by Meta in every webhook). `404` if no school has it.

### `GET /schools/{school_id}`
Returns the **school context**. Only **enabled** FAQs are included. The assistant caches it for at most 60 s.

```json
{
  "id": "6f1c…",
  "name": "Sunrise Primary School",
  "settings": {
    "assistant_enabled": true,
    "timezone": "Asia/Kathmandu",
    "office_hours": {"mon": [["08:00","16:00"]], "tue": [["08:00","16:00"]], "sat": [], "sun": []},
    "holidays": [{"date": "2026-12-17", "name": "Founders' Day"}],
    "greeting": "Namaste! Welcome to …",
    "tone": "friendly",
    "languages": ["en", "ne", "hi"],
    "default_language": "en"
  },
  "whatsapp": {
    "phone_number_id": "1234567890",
    "display_number": "+977 980-0000001",
    "waba_id": "9876543210",
    "access_token": "EAAG…",
    "graph_version": "v21.0"
  },
  "faqs": [
    {"id": "f1", "question": "What are the school timings?", "answer": "8:00 AM to 2:30 PM…",
     "keywords": ["timing", "hours"], "topic": "timings", "updated_at": "2026-11-27T08:00:00+00:00"}
  ],
  "staff": [
    {"id": "s1", "name": "Sita Sharma", "role": "principal", "phone": "97798…", "email": "…",
     "can_reply": true, "notify_urgent": true}
  ],
  "updated_at": "2026-11-27T08:00:00+00:00"
}
```

> `whatsapp.access_token` is returned only over this signed channel. If you prefer
> that KidzCorner never holds Meta tokens, the assistant can own them instead
> (Embedded Signup callback stores them in the assistant). The field can then be omitted.

### `POST /schools/{school_id}/conversations`
Find or create the conversation for a parent (one per school + parent phone).

Request: `{"parent_phone": "9779811111111", "parent_name": "Asha", "channel": "whatsapp"}`

Response:
```json
{"id": "c1", "school_id": "…", "parent_phone": "9779811111111", "parent_name": "Asha",
 "channel": "whatsapp", "status": "bot", "is_new": true, "last_inbound_at": null}
```
`status`: `bot` (assistant answers) · `needs_staff` (something was passed to staff) · `taken_over` (staff paused the assistant for this parent; the assistant stays silent).

### `GET /schools/{school_id}/conversations/{conversation_id}`
Same shape as above. Used before delivering a staff reply.

### `PATCH /schools/{school_id}/conversations/{conversation_id}`
`{"status": "needs_staff"}`

### `GET /schools/{school_id}/conversations/{conversation_id}/messages?limit=7`
Recent messages, oldest first. Used only as context for follow-up questions.
```json
{"messages": [{"id": "m1", "direction": "inbound", "sender": "parent", "body": "…", "created_at": "…"}]}
```

### `POST /schools/{school_id}/conversations/{conversation_id}/messages` → `201 {"id": "m1", "created_at": "…"}`
The assistant logs **every** inbound and outbound message so it appears in the inbox.
```json
{
  "direction": "inbound | outbound",
  "sender": "parent | assistant | staff | system",
  "message_type": "text | voice | other",
  "body": "When are fees due?",
  "wa_message_id": "wamid.HBg…",
  "delivery_status": "received | sent | failed",
  "staff_id": null,
  "info": {"transcribed": false}
}
```
For voice notes, `body` is the transcript.

### `PATCH /schools/{school_id}/messages/{message_id}`
Merges decision details after processing, or updates delivery status:
```json
{"info": {"decision": "answered", "topic": "fees", "faq_ids": ["f4"], "engine": "openai", "language": "en"},
 "delivery_status": "sent"}
```
`info.decision` ∈ `answered | no_answer | urgent | greeting | thanks | paused | assistant_off | unsupported | voice_failed`.
KidzCorner can use `decision` and `topic` for the **Basic reports** screen.

### `POST /schools/{school_id}/handoffs` → `201 {"id": "h1", "status": "open"}`
A question passed to staff (an unanswered question or an urgent message).
```json
{
  "conversation_id": "c1",
  "message_id": "m1",
  "question": "My son was hurt at the playground",
  "reason": "no_answer | urgent | assistant_off | unsupported | voice_failed",
  "priority": "normal | urgent",
  "urgent_category": "medical | safety | bullying | complaint | null",
  "topic": "transport"
}
```
KidzCorner should:
* show `reason = no_answer | voice_failed | unsupported` under **Unanswered questions** (the principal can convert them to FAQs),
* alert staff with `notify_urgent = true` **immediately** when `priority = urgent` (push, SMS or email),
* set the conversation to `needs_staff` if it was `bot`.

---

## 3. Endpoints the assistant exposes (KidzCorner calls these)

Base: `{ASSISTANT_URL}/api/v1/kidzcorner`, signed with `KC_TO_ASSISTANT_SECRET`.

### `GET /health` → `{"ok": true}`

### `POST /messages`: deliver a staff reply to the parent
```json
{"school_id": "…", "conversation_id": "c1", "text": "Hi, the bus will be 10 minutes late today.",
 "staff_id": "s1", "message_id": "m9"}
```
* `message_id` is optional. If KidzCorner already stored the message, pass its id and the assistant only updates its delivery status. Otherwise the assistant logs it.
* `403` if the staff member is not allowed to reply.
* `409` if more than 24 h have passed since the parent's last message (a WhatsApp rule; an approved template message is needed).
* `502` if Meta rejected the message (body has `error`).

Response: `{"message_id": "m9", "ok": true, "wa_message_id": "wamid…", "error": null}`

### `POST /events`: make changes apply instantly
```json
{"type": "faq.updated", "school_id": "…"}
```
Types: `faq.updated`, `faq.deleted`, `settings.updated`, `staff.updated`, `whatsapp.updated`, `school.deleted`,
`conversation.taken_over`, `conversation.released`.
Without events, changes still apply within 60 seconds (cache TTL).

---

## 4. Meta webhook (assistant)

* `GET /webhooks/whatsapp`: subscription verification (`hub.verify_token` = `META_VERIFY_TOKEN`).
* `POST /webhooks/whatsapp`: one URL for all schools. Verified with `X-Hub-Signature-256` (Meta app secret).
  The school is resolved from `metadata.phone_number_id`. Duplicate deliveries are ignored by `wamid`.

## 5. Onboarding a school's number (Phase 2)

1. In KidzCorner the school clicks **Connect WhatsApp**, which launches Meta **Embedded Signup** (about 10–15 min).
   Coexistence lets a school keep using the WhatsApp Business app on the same number.
2. The signup returns `waba_id`, `phone_number_id` and a code that is exchanged for a business token.
3. KidzCorner saves them and sends `whatsapp.updated`. The assistant subscribes the WABA to the app's webhook.
4. Parents see the school's verified business name. There is no shared number.
