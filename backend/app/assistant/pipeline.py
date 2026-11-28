"""The parent-message pipeline (spec section 2).

1. Identify the school from the WhatsApp number (done by the caller).
2. Log the inbound message to KidzCorner (every message appears in the inbox).
3. If staff took over the chat -> stay silent, staff handles it.
4. If the assistant is switched off -> pass to staff, no AI.
5. Urgent (keywords, then AI) -> pass to staff immediately, fixed acknowledgement only.
6. Approved FAQ answer found -> reply.
7. Otherwise -> pass to staff and tell the parent, incl. when to expect a reply.
"""
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from flask import current_app

from ..extensions import db
from ..kidzcorner.client import get_client
from ..kidzcorner.schemas import ConversationState, SchoolContext
from ..models import ProcessedInbound
from ..whatsapp.gateway import InboundMessage, MetaCloudGateway, SendResult, SimulatorGateway
from . import enrolment, templates
from .ai import AnswerResult, KeywordEngine, detect_language, get_engine
from .hours import describe_opening, is_office_open, next_opening
from .urgency import detect_urgency

log = logging.getLogger(__name__)

WHATSAPP_SESSION_WINDOW = timedelta(hours=24)


@dataclass
class PipelineOutcome:
    conversation_id: Optional[str] = None
    inbound_message_id: Optional[str] = None
    action: str = ""  # answered | handoff | urgent | paused | duplicate | assistant_off | greeting | thanks
    reply: Optional[str] = None
    reply_message_id: Optional[str] = None
    handoff_id: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def gateway_for(channel: str, school: SchoolContext):
    if channel == "simulator":
        return SimulatorGateway()
    return MetaCloudGateway(school.graph_version or current_app.config["META_GRAPH_VERSION"])


def _already_processed(wa_message_id: Optional[str], school_id: str) -> bool:
    if not wa_message_id:
        return False
    if db.session.get(ProcessedInbound, wa_message_id):
        return True
    db.session.add(ProcessedInbound(wa_message_id=wa_message_id, school_id=school_id))
    db.session.commit()
    return False


def _localize(engine, key: str, lang: str, school: SchoolContext, **kwargs) -> str:
    """Fixed template in the parent's language (AI translation only if no built-in version)."""
    if templates.has_language(key, lang) or isinstance(engine, KeywordEngine):
        return templates.render(key, lang, school.tone, **kwargs)
    return engine.translate(templates.render(key, "en", school.tone, **kwargs), lang)


def _send(client, school: SchoolContext, conv: ConversationState, text: str, sender: str, info: Dict[str, Any]) -> tuple:
    gateway = gateway_for(conv.channel, school)
    result: SendResult = gateway.send_text(school, conv.parent_phone, text)
    msg_id = client.log_message(
        school.id,
        conv.id,
        {
            "direction": "outbound",
            "sender": sender,
            "message_type": "text",
            "body": text,
            "wa_message_id": result.wa_message_id,
            "delivery_status": "sent" if result.ok else "failed",
            "info": {**info, **({"error": result.error} if result.error else {})},
        },
    )
    return msg_id, result


def handle_inbound(school: SchoolContext, msg: InboundMessage, channel: str = "whatsapp") -> PipelineOutcome:
    client = get_client()
    outcome = PipelineOutcome()

    if _already_processed(msg.wa_message_id, school.id):
        outcome.action = "duplicate"
        return outcome

    conv = client.upsert_conversation(school.id, msg.parent_phone, msg.parent_name, channel)
    outcome.conversation_id = conv.id
    engine = get_engine()

    # ---- Voice notes -> text ------------------------------------------------
    text = (msg.text or "").strip()
    voice_failed = False
    if msg.message_type == "voice":
        text, voice_failed = _transcribe(engine, school, msg, channel)

    inbound_id = client.log_message(
        school.id,
        conv.id,
        {
            "direction": "inbound",
            "sender": "parent",
            "message_type": msg.message_type,
            "body": text if text else ("[voice note]" if msg.message_type == "voice" else f"[{msg.raw_type or 'unsupported'} message]"),
            "wa_message_id": msg.wa_message_id,
            "delivery_status": "received",
            "info": {"transcribed": msg.message_type == "voice" and not voice_failed},
        },
    )
    outcome.inbound_message_id = inbound_id
    lang = detect_language(text, school.languages, school.default_language)

    def handoff(reason: str, reply_key: Optional[str], priority: str = "normal", category: Optional[str] = None,
                topic: Optional[str] = None, extra: Optional[Dict[str, Any]] = None, reply_lang: Optional[str] = None):
        outcome.handoff_id = client.create_handoff(
            school.id,
            {
                "conversation_id": conv.id,
                "message_id": inbound_id,
                "question": text or "[no text]",
                "reason": reason,
                "priority": priority,
                "urgent_category": category,
                "topic": topic,
            },
        )
        info = {"kind": f"handoff:{reason}", "handoff_id": outcome.handoff_id, **(extra or {})}
        client.update_message(school.id, inbound_id, {"info": {"decision": reason, "topic": topic, "urgent": priority == "urgent", "urgent_category": category, **(extra or {})}})
        if reply_key:
            reply = _handoff_reply(engine, school, reply_key, reply_lang or lang)
            outcome.reply = reply
            outcome.reply_message_id, _ = _send(client, school, conv, reply, "system", info)
        return outcome

    # ---- Staff took over: assistant stays silent ----------------------------
    if conv.status == "taken_over":
        client.update_message(school.id, inbound_id, {"info": {"decision": "paused"}})
        outcome.action = "paused"
        return outcome

    # ---- Assistant switched off for this school ------------------------------
    if not school.assistant_enabled:
        outcome.action = "assistant_off"
        return handoff("assistant_off", None)

    if msg.message_type == "other":
        outcome.action = "handoff"
        return handoff("unsupported", "unsupported")

    if voice_failed:
        outcome.action = "handoff"
        return handoff("voice_failed", "voice_failed")

    # ---- Urgent: keywords first (no AI involved) ------------------------------
    urgency = detect_urgency(text)
    if urgency.is_urgent:
        outcome.action = "urgent"
        outcome.details = {"urgent_category": urgency.category, "matched": urgency.matched, "detector": "keywords"}
        return handoff("urgent", "urgent", "urgent", urgency.category, extra={"detector": "keywords", "matched": urgency.matched})

    # ---- Enrolment conversation (invite buttons, then age, address, email) ---
    step = enrolment.handle(school.id, school.name, conv.parent_phone, msg.parent_name or conv.parent_name, text)
    if step is not None:
        outcome.action = "enrolment"
        outcome.details = {"enrolment": step.stage}
        client.update_message(school.id, inbound_id, {"info": {"decision": "enrolment", "enrolment": step.stage}})
        outcome.reply = step.reply
        outcome.reply_message_id, _ = _send(client, school, conv, step.reply, "assistant", {"kind": "enrolment", "enrolment": step.stage})
        return outcome

    # ---- Ask the answer engine (it also double-checks urgency) ---------------
    history = _history(client, school.id, conv.id, inbound_id)
    result: AnswerResult = engine.answer(text, school, history)
    outcome.details = {"engine": result.engine, "score": result.score, "faq_ids": result.faq_ids, "topic": result.topic, "language": result.language}

    if result.urgent:
        outcome.action = "urgent"
        return handoff("urgent", "urgent", "urgent", result.urgent_category or "other", result.topic,
                       extra={"detector": result.engine}, reply_lang=result.language)

    decision_info = {"decision": result.intent if result.intent in ("greeting", "thanks") else ("answered" if result.answered else "no_answer"),
                     "topic": result.topic, "engine": result.engine, "faq_ids": result.faq_ids, "language": result.language}

    if result.answered:
        if result.intent == "greeting":
            reply = school.greeting
            if result.language != school.default_language:
                reply = engine.translate(reply, result.language)
            outcome.action = "greeting"
        elif result.intent == "thanks":
            reply = _localize(engine, "thanks", result.language, school)
            outcome.action = "thanks"
        else:
            reply = result.answer
            if conv.is_new and school.greeting:
                greeting = school.greeting if result.language == school.default_language else engine.translate(school.greeting, result.language)
                reply = f"{greeting}\n\n{reply}"
            outcome.action = "answered"
        client.update_message(school.id, inbound_id, {"info": decision_info})
        outcome.reply = reply
        outcome.reply_message_id, _ = _send(
            client, school, conv, reply, "assistant",
            {"kind": outcome.action, "faq_ids": result.faq_ids, "engine": result.engine, "language": result.language},
        )
        return outcome

    outcome.action = "handoff"
    return handoff("no_answer", "handoff", topic=result.topic, extra={"engine": result.engine}, reply_lang=result.language)


def _handoff_reply(engine, school: SchoolContext, key: str, lang: str) -> str:
    if key == "handoff" and not is_office_open(school.timezone, school.office_hours, school.holidays):
        when = describe_opening(next_opening(school.timezone, school.office_hours, school.holidays))
        return _localize(engine, "handoff_closed", lang, school, when=when)
    return _localize(engine, key, lang, school)


def _transcribe(engine, school: SchoolContext, msg: InboundMessage, channel: str) -> tuple:
    if msg.mock_transcript:
        return msg.mock_transcript.strip(), False
    if not hasattr(engine, "transcribe"):
        log.info("Voice note received but no OpenAI key is configured; passing to staff")
        return "", True
    try:
        audio, mime = msg.audio_bytes, msg.audio_mime
        if audio is None and msg.media_id:
            audio, mime = gateway_for(channel, school).download_media(school, msg.media_id)
        if not audio:
            return "", True
        text = engine.transcribe(audio, mime or "audio/ogg")
        return text, not bool(text)
    except Exception:
        log.exception("Voice transcription failed")
        return "", True


def _history(client, school_id: str, conversation_id: str, exclude_id: str) -> List[Dict[str, Any]]:
    try:
        items = client.recent_messages(school_id, conversation_id, limit=7)
    except Exception:
        log.exception("Could not load conversation history")
        return []
    return [m for m in items if m["id"] != exclude_id][-6:]


# --------------------------------------------------------------------------
# Staff replies (KidzCorner -> assistant -> parent)
# --------------------------------------------------------------------------
class DeliveryError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def deliver_staff_reply(school: SchoolContext, conversation_id: str, text: str, staff_id: Optional[str],
                        message_id: Optional[str] = None) -> Dict[str, Any]:
    """Send a staff reply to the parent. If KidzCorner already stored the message, pass message_id."""
    client = get_client()
    conv = client.get_conversation(school.id, conversation_id)
    if conv is None:
        raise DeliveryError("Conversation not found", 404)
    if not text.strip():
        raise DeliveryError("Reply text is empty")
    if staff_id:
        staff = next((s for s in school.staff if s.id == staff_id), None)
        if staff is None or not staff.can_reply:
            raise DeliveryError("This staff member is not allowed to reply", 403)

    # WhatsApp only allows free-form messages within 24h of the parent's last message.
    if conv.channel != "simulator" and conv.last_inbound_at:
        last = datetime.fromisoformat(conv.last_inbound_at)
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - last > WHATSAPP_SESSION_WINDOW:
            raise DeliveryError(
                "More than 24 hours since the parent's last message. WhatsApp requires an approved template message.", 409
            )

    result = gateway_for(conv.channel, school).send_text(school, conv.parent_phone, text)
    payload = {
        "wa_message_id": result.wa_message_id,
        "delivery_status": "sent" if result.ok else "failed",
        "info": {"kind": "staff_reply", **({"error": result.error} if result.error else {})},
    }
    if message_id:
        client.update_message(school.id, message_id, payload)
    else:
        message_id = client.log_message(
            school.id, conv.id,
            {"direction": "outbound", "sender": "staff", "staff_id": staff_id, "message_type": "text", "body": text, **payload},
        )
    return {"message_id": message_id, "ok": result.ok, "error": result.error, "wa_message_id": result.wa_message_id}
