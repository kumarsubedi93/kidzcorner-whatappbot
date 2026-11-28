# WhatsApp message templates: enrolment

The first message a school sends a parent: an invitation to enrol their child. If the parent says yes, the assistant asks
three questions (child's age, address, email) and then sends the enrolment link: **https://kidzcorner.live/**

Submit the templates below in **Meta Business Manager → WhatsApp Manager → Message templates → Create template**.
The names, language codes and button titles must match exactly: the backend sends them by name and recognises the
parent's answer by the button title.

---

## Dev and production modes

Set with `WHATSAPP_MODE` in `backend/.env`.

| Mode | Greeting and enrolment invite | Use it when |
|---|---|---|
| `dev` (current on the server) | **Simple text**, no templates or buttons. The parent replies YES, NOT NOW or STOP. | Testing, before the templates and display name are approved |
| `production` | The **approved templates below**, with reply buttons inside the 24-hour window | After Meta approves the display name and both templates |

The templates in this file are the **production** templates. Switching to production only means changing
`WHATSAPP_MODE=production` and reloading the backend; nothing else changes.

In both modes, the number's **display name must be approved** by Meta before WhatsApp delivers anything (error 131037).

---

## How the flow works

| # | Message | Type | Needs Meta approval |
|---|---|---|---|
| 1 | Enrolment invite with 3 buttons | Template `enrolment_invite` (Marketing) | **Yes** |
| 2 | "How old is your child?" | Normal session message | No |
| 3 | "What is your home address?" | Normal session message | No |
| 4 | "And your email address…?" | Normal session message | No |
| 5 | Summary + enrolment link | Normal session message | No |
| 5b | Enrolment link, when more than 24 h have passed | Template `enrolment_link` (Utility) | **Yes** (backup) |

WhatsApp only lets a business start a conversation with an approved template. Once the parent replies (tapping a button
counts), the business may send normal messages for 24 hours, which is when messages 2 to 5 are sent.

When the parent has messaged the school in the last 24 hours, the backend sends message 1 as an **interactive message
with the same text and buttons**, so it works before the template is approved.

If Meta refuses buttons because the number's **display name is not approved yet** (error 131037), the invite goes
as plain text instead and asks the parent to reply **YES**, **NOT NOW** or **STOP**. After an invite, typed replies
work the same as the buttons.

---

## Template 1: `enrolment_invite`

| Field | Value |
|---|---|
| Name | `enrolment_invite` |
| Category | **Marketing** |
| Language | English (`en`) |

**Header** (Text)

```
Admissions open at {{1}}
```

Sample for {{1}}: `Sunrise Primary School`

**Body**

```
Namaste {{1}}! 👋

Admissions are now open at {{2}}. Would you like to enrol your child with us?

Tap *Yes, I'm interested* and we'll ask you three quick questions to get started.
```

Samples: {{1}} = `Asha` (parent's first name), {{2}} = `Sunrise Primary School`

**Footer**

```
Sent via KidzCorner
```

**Buttons** (Quick reply, in this order)

| # | Type | Text (exactly) |
|---|---|---|
| 1 | Custom quick reply | `Yes, I'm interested` |
| 2 | Custom quick reply | `Not right now` |
| 3 | Marketing opt-out | `Stop messages` |

Notes

- Variables are numbered separately in each part: the header has its own `{{1}}`, the body has `{{1}}` and `{{2}}`.
  The backend fills header {{1}} with the school name, body {{1}} with the parent's first name and body {{2}} with the
  school name.
- Footers cannot contain variables, so the footer is fixed text.
- Marketing templates may only be sent to parents who agreed to receive WhatsApp messages from the school, and Meta charges
  per marketing conversation.

---

## Template 2: `enrolment_link` (backup)

Used only if a parent finishes the questions more than 24 hours after their last message. It isn't sent automatically yet;
it's ready for when staff need to re-send the link.

| Field | Value |
|---|---|
| Name | `enrolment_link` |
| Category | **Utility** |
| Language | English (`en`) |

**Body**

```
Hi {{1}}, thank you for your interest in {{2}}. You can complete your child's enrolment using the button below.
```

Samples: {{1}} = `Asha`, {{2}} = `Sunrise Primary School`

**Button** (Call to action → Visit website)

| Type | Button text | URL type | URL |
|---|---|---|---|
| Visit website | `Complete enrolment` | Static | `https://kidzcorner.live/` |

---

## Session messages (no approval needed)

Sent by the assistant inside the 24-hour window. Defined in `backend/app/assistant/enrolment.py`.

| Step | Trigger | Message |
|---|---|---|
| Age | Parent taps **Yes, I'm interested** | Wonderful! How old is your child? |
| Age, again | Reply has no age from 1 to 18 | Sorry, I didn't catch that. Please reply with your child's age as a number, for example 4. |
| Address | Valid age | Thank you. What is your home address? |
| Address, again | Fewer than 5 characters | Please share your full home address, for example: Ward 4, Baneshwor, Kathmandu. |
| Email | Address received | And your email address, so we can send you the enrolment details? |
| Email, again | Not a valid email | That doesn't look like an email address. Please type it again, for example name@example.com. |
| Done | Valid email | See below |
| Not now | Parent taps **Not right now** | No problem, thank you for letting us know. If you change your mind, just reply here anytime. |
| Opt out | Parent taps **Stop messages** or types STOP | You won't receive promotional messages from {school} again. You can still message us anytime with questions. |

**Done** message:

```
Thank you, {first name}! 🎉 We have your details:
• Child's age: {age}
• Address: {address}
• Email: {email}

Please complete the enrolment here: https://kidzcorner.live/

Our team will contact you if anything else is needed.
```

Urgent messages (illness, injury, safety) always go straight to staff, even in the middle of the enrolment questions.
Parents who opt out are never sent the invite again.

---

## Backend settings

Set in `backend/.env`. The defaults match this file.

| Variable | Default |
|---|---|
| `ENROLMENT_INVITE_TEMPLATE` | `enrolment_invite` |
| `ENROLMENT_TEMPLATE_LANG` | `en` |
| `ENROLMENT_URL` | `https://kidzcorner.live/` |

Where the answers go: each parent's record (`kc_parents`: `enrol_status`, `child_age`, `address`, `email`, `opted_out`),
shown in the simulator's **Parents** list. In Phase 2 they go to the parent's record in KidzCorner.
