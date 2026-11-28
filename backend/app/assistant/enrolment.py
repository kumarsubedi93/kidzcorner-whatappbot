"""Enrolment conversation: invite a parent, collect the child's age, address and email,
then send the enrolment link.

The first message is the approved WhatsApp template ``enrolment_invite`` (or, inside the
24-hour window, the same text as an interactive message with three buttons). Everything
after the parent taps "Yes, I'm interested" is a normal session message.

Phase 1 keeps the answers on the ``kc_parents`` stand-in table; in Phase 2 they go to
KidzCorner's parent record instead.
"""
import re
from dataclasses import dataclass
from typing import Optional

from flask import current_app

from ..extensions import db
from ..models import Parent, utcnow

# Button titles (WhatsApp limit: 20 characters each). Template quick replies must match.
BTN_YES = "Yes, I'm interested"
BTN_NO = "Not right now"
BTN_STOP = "Stop messages"
BUTTONS = (BTN_YES, BTN_NO, BTN_STOP)

ASKING = ("asked_age", "asked_address", "asked_email")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
AGE_RE = re.compile(r"\b(\d{1,2})\b")

Q_AGE = "Wonderful! How old is your child?"
Q_AGE_AGAIN = "Sorry, I didn't catch that. Please reply with your child's age as a number, for example 4."
Q_ADDRESS = "Thank you. What is your home address?"
Q_ADDRESS_AGAIN = "Please share your full home address, for example: Ward 4, Baneshwor, Kathmandu."
Q_EMAIL = "And your email address, so we can send you the enrolment details?"
Q_EMAIL_AGAIN = "That doesn't look like an email address. Please type it again, for example name@example.com."
DECLINED = "No problem, thank you for letting us know. If you change your mind, just reply here anytime."
OPTED_OUT = "You won't receive promotional messages from {school} again. You can still message us anytime with questions."


def invite_text(school_name: str, parent_name: str) -> str:
    """The approved template's wording, used for the interactive version inside the 24-hour window."""
    first = (parent_name or "").split(" ")[0] or "there"
    return (
        f"Namaste {first}! 👋\n\n"
        f"Admissions are now open at {school_name}. Would you like to enrol your child with us?\n\n"
        f"Tap *{BTN_YES}* and we'll ask you three quick questions to get started."
    )


def invite_text_plain(school_name: str, parent_name: str) -> str:
    """Same invite without buttons, for numbers that cannot send interactive messages yet."""
    first = (parent_name or "").split(" ")[0] or "there"
    return (
        f"Namaste {first}! 👋\n\n"
        f"Admissions are now open at {school_name}. Would you like to enrol your child with us?\n\n"
        f"Reply *YES* and we'll ask you three quick questions to get started.\n"
        f"Reply *NOT NOW* if you're not interested, or *STOP* to stop these messages."
    )


def completion_text(p: Parent) -> str:
    first = (p.name or "").split(" ")[0] or "there"
    return (
        f"Thank you, {first}! 🎉 We have your details:\n"
        f"• Child's age: {p.child_age}\n"
        f"• Address: {p.address}\n"
        f"• Email: {p.email}\n\n"
        f"Please complete the enrolment here: {current_app.config['ENROLMENT_URL']}\n\n"
        f"Our team will contact you if anything else is needed."
    )


@dataclass
class EnrolmentStep:
    reply: str
    stage: str  # the parent's enrol_status after this message


def _norm(text: str) -> str:
    return re.sub(r"[\s’'`]+", " ", (text or "").strip().lower()).strip(" .!")


def _is(text: str, label: str) -> bool:
    return _norm(text) == _norm(label)


def find_or_create_parent(school_id: str, phone: str, name: Optional[str]) -> Parent:
    p = Parent.query.filter_by(school_id=school_id, phone=phone).first()
    if p is None:
        p = Parent(school_id=school_id, phone=phone, name=(name or "").strip() or f"Parent +{phone}")
        db.session.add(p)
    return p


def handle(school_id: str, school_name: str, phone: str, parent_name: Optional[str], text: str) -> Optional[EnrolmentStep]:
    """Advance the enrolment conversation. Returns None when the message is not part of it."""
    text = (text or "").strip()
    p = Parent.query.filter_by(school_id=school_id, phone=phone).first()
    stage = (p.enrol_status if p else None) or "none"

    if _is(text, BTN_STOP) or _norm(text) in ("stop", "unsubscribe"):
        p = p or find_or_create_parent(school_id, phone, parent_name)
        p.opted_out = True
        return _save(p, "opted_out", OPTED_OUT.format(school=school_name))

    invited = stage in ("invited", "declined")
    if _is(text, BTN_YES) or (invited and _norm(text) in ("yes", "y", "yes please", "interested", "ok", "okay")):
        p = p or find_or_create_parent(school_id, phone, parent_name)
        p.opted_out = False
        return _save(p, "asked_age", Q_AGE)

    if (_is(text, BTN_NO) or _norm(text) in ("not now", "no", "no thanks")) and stage in ("invited", *ASKING):
        return _save(p, "declined", DECLINED)

    if stage == "asked_age":
        m = AGE_RE.search(text)
        age = int(m.group(1)) if m else 0
        if not 1 <= age <= 18:
            return EnrolmentStep(Q_AGE_AGAIN, stage)
        p.child_age = age
        return _save(p, "asked_address", Q_ADDRESS)

    if stage == "asked_address":
        if len(text) < 5:
            return EnrolmentStep(Q_ADDRESS_AGAIN, stage)
        p.address = text[:500]
        return _save(p, "asked_email", Q_EMAIL)

    if stage == "asked_email":
        email = text.split()[0] if text else ""
        if not EMAIL_RE.match(email):
            return EnrolmentStep(Q_EMAIL_AGAIN, stage)
        p.email = email[:200]
        p.enrol_status = "completed"
        p.enrol_updated_at = utcnow()
        db.session.commit()
        return EnrolmentStep(completion_text(p), "completed")

    return None


def _save(p: Parent, stage: str, reply: str) -> EnrolmentStep:
    p.enrol_status = stage
    p.enrol_updated_at = utcnow()
    db.session.commit()
    return EnrolmentStep(reply, stage)
