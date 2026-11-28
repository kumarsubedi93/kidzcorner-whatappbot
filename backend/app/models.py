"""Database models.

Two groups of tables live here:

* ``kc_*`` tables are a *stand-in for KidzCorner* during Phase 1. KidzCorner is the
  real source of truth for schools, FAQs, staff and conversations. When the real
  integration happens (KIDZCORNER_MODE=http) the assistant stops reading these and
  calls the KidzCorner API instead (see docs/kidzcorner-api.md).
* ``assistant_*`` tables belong to the assistant service itself and stay in every
  mode (platform credentials, webhook idempotency).
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, UniqueConstraint

from .extensions import db


def _uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


DEFAULT_OFFICE_HOURS = {
    "mon": [["08:00", "16:00"]],
    "tue": [["08:00", "16:00"]],
    "wed": [["08:00", "16:00"]],
    "thu": [["08:00", "16:00"]],
    "fri": [["08:00", "16:00"]],
    "sat": [],
    "sun": [],
}


# --------------------------------------------------------------------------
# KidzCorner stand-in tables
# --------------------------------------------------------------------------
class School(db.Model):
    __tablename__ = "kc_schools"

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    name = db.Column(db.String(200), nullable=False)

    # WhatsApp Business Platform identity. phone_number_id is what Meta puts in
    # every webhook, so it is how we identify the school for an inbound message.
    whatsapp_display_number = db.Column(db.String(32))
    phone_number_id = db.Column(db.String(64), unique=True, index=True)
    waba_id = db.Column(db.String(64))
    access_token_enc = db.Column(db.Text)  # Fernet-encrypted

    assistant_enabled = db.Column(db.Boolean, nullable=False, default=True)

    timezone = db.Column(db.String(64), nullable=False, default="Asia/Kathmandu")
    office_hours = db.Column(JSON, nullable=False, default=lambda: dict(DEFAULT_OFFICE_HOURS))

    greeting = db.Column(
        db.Text,
        nullable=False,
        default="Hello! I'm the school's WhatsApp assistant. Ask me about timings, holidays, fees, admissions, uniform, transport and more.",
    )
    tone = db.Column(db.String(16), nullable=False, default="friendly")  # friendly | formal
    languages = db.Column(JSON, nullable=False, default=lambda: ["en"])
    default_language = db.Column(db.String(8), nullable=False, default="en")

    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    faqs = db.relationship("FAQ", backref="school", cascade="all, delete-orphan", lazy="dynamic")
    holidays = db.relationship("Holiday", backref="school", cascade="all, delete-orphan", lazy="dynamic")
    staff = db.relationship("Staff", backref="school", cascade="all, delete-orphan", lazy="dynamic")
    parents = db.relationship("Parent", backref="school", cascade="all, delete-orphan", lazy="dynamic")


class Holiday(db.Model):
    __tablename__ = "kc_holidays"

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    school_id = db.Column(db.String(36), db.ForeignKey("kc_schools.id", ondelete="CASCADE"), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False)
    name = db.Column(db.String(200), nullable=False)


class Staff(db.Model):
    __tablename__ = "kc_staff"

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    school_id = db.Column(db.String(36), db.ForeignKey("kc_schools.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(200))
    phone = db.Column(db.String(32))
    role = db.Column(db.String(32), nullable=False, default="staff")  # principal | staff
    can_reply = db.Column(db.Boolean, nullable=False, default=True)
    notify_urgent = db.Column(db.Boolean, nullable=False, default=False)


class Parent(db.Model):
    """Parents registered with a school (demo data; KidzCorner owns this list in Phase 2)."""

    __tablename__ = "kc_parents"
    __table_args__ = (UniqueConstraint("school_id", "phone", name="uq_parent_school_phone"),)

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    school_id = db.Column(db.String(36), db.ForeignKey("kc_schools.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(32), nullable=False)  # WhatsApp number, digits only with country code
    child_name = db.Column(db.String(200))
    child_class = db.Column(db.String(64))
    # Enrolment conversation (see assistant/enrolment.py)
    # none | invited | asked_age | asked_address | asked_email | completed | declined | opted_out
    enrol_status = db.Column(db.String(16), nullable=False, default="none")
    child_age = db.Column(db.Integer)
    address = db.Column(db.Text)
    email = db.Column(db.String(200))
    opted_out = db.Column(db.Boolean, nullable=False, default=False)  # no promotional templates
    enrol_updated_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class FAQ(db.Model):
    __tablename__ = "kc_faqs"

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    school_id = db.Column(db.String(36), db.ForeignKey("kc_schools.id", ondelete="CASCADE"), nullable=False, index=True)
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, nullable=False)
    keywords = db.Column(db.Text, nullable=False, default="")  # comma separated, helps matching
    topic = db.Column(db.String(64), nullable=False, default="general")
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Conversation(db.Model):
    __tablename__ = "kc_conversations"
    __table_args__ = (UniqueConstraint("school_id", "parent_phone", name="uq_conversation_school_parent"),)

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    school_id = db.Column(db.String(36), db.ForeignKey("kc_schools.id", ondelete="CASCADE"), nullable=False, index=True)
    parent_phone = db.Column(db.String(32), nullable=False)
    parent_name = db.Column(db.String(200))
    channel = db.Column(db.String(16), nullable=False, default="whatsapp")  # whatsapp | simulator
    # bot         -> assistant answers
    # needs_staff -> something was passed to staff, assistant keeps answering FAQs
    # taken_over  -> a staff member paused the assistant for this parent
    status = db.Column(db.String(16), nullable=False, default="bot")
    taken_over_by = db.Column(db.String(36), db.ForeignKey("kc_staff.id", ondelete="SET NULL"))
    last_inbound_at = db.Column(db.DateTime(timezone=True))
    last_message_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)

    school = db.relationship("School")
    messages = db.relationship(
        "Message", backref="conversation", cascade="all, delete-orphan", lazy="dynamic", order_by="Message.created_at"
    )


class Message(db.Model):
    __tablename__ = "kc_messages"

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    conversation_id = db.Column(
        db.String(36), db.ForeignKey("kc_conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    school_id = db.Column(db.String(36), db.ForeignKey("kc_schools.id", ondelete="CASCADE"), nullable=False, index=True)
    direction = db.Column(db.String(8), nullable=False)  # inbound | outbound
    sender = db.Column(db.String(16), nullable=False)  # parent | assistant | staff | system
    staff_id = db.Column(db.String(36), db.ForeignKey("kc_staff.id", ondelete="SET NULL"))
    message_type = db.Column(db.String(16), nullable=False, default="text")  # text | voice | other
    body = db.Column(db.Text, nullable=False, default="")
    wa_message_id = db.Column(db.String(128), index=True)
    delivery_status = db.Column(db.String(16), nullable=False, default="sent")  # sent | failed | received
    info = db.Column(JSON, nullable=False, default=dict)  # decision details: faq ids, topic, urgency...
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, index=True)


class Handoff(db.Model):
    """A question passed to staff: either unanswered or urgent."""

    __tablename__ = "kc_handoffs"

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    school_id = db.Column(db.String(36), db.ForeignKey("kc_schools.id", ondelete="CASCADE"), nullable=False, index=True)
    conversation_id = db.Column(
        db.String(36), db.ForeignKey("kc_conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    message_id = db.Column(db.String(36), db.ForeignKey("kc_messages.id", ondelete="SET NULL"))
    question = db.Column(db.Text, nullable=False)
    # no_answer | urgent | assistant_off | taken_over | unsupported | voice_failed
    reason = db.Column(db.String(24), nullable=False)
    priority = db.Column(db.String(8), nullable=False, default="normal")  # normal | urgent
    urgent_category = db.Column(db.String(32))
    topic = db.Column(db.String(64))
    status = db.Column(db.String(16), nullable=False, default="open")  # open | replied | converted | dismissed
    faq_id = db.Column(db.String(36), db.ForeignKey("kc_faqs.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, index=True)
    resolved_at = db.Column(db.DateTime(timezone=True))

    conversation = db.relationship("Conversation")


# --------------------------------------------------------------------------
# Assistant-owned tables
# --------------------------------------------------------------------------
class PlatformSettings(db.Model):
    """Single-row table with platform-level credentials editable from the test UI."""

    __tablename__ = "assistant_platform_settings"

    id = db.Column(db.Integer, primary_key=True, default=1)
    openai_api_key_enc = db.Column(db.Text)
    openai_model = db.Column(db.String(64))
    openai_transcribe_model = db.Column(db.String(64))
    meta_app_secret_enc = db.Column(db.Text)
    meta_verify_token = db.Column(db.String(128))
    meta_graph_version = db.Column(db.String(16))
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ProcessedInbound(db.Model):
    """Idempotency: Meta can deliver the same webhook more than once."""

    __tablename__ = "assistant_processed_inbound"

    wa_message_id = db.Column(db.String(128), primary_key=True)
    school_id = db.Column(db.String(36), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
