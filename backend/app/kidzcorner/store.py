"""Phase 1 stand-in for the KidzCorner database.

Every function returns plain dicts shaped exactly like the KidzCorner API
responses documented in docs/kidzcorner-api.md, so the local client and the
mock HTTP API share one implementation of the contract.
"""
from datetime import datetime
from typing import Any, Dict, Optional

from flask import current_app

from ..extensions import db
from ..models import FAQ, Conversation, Handoff, Message, School, Staff, utcnow
from ..security import decrypt


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def school_payload(school: School, include_secrets: bool = True) -> Dict[str, Any]:
    from ..platform import get_platform_settings  # local import to avoid a cycle

    faqs = school.faqs.filter_by(enabled=True).order_by(FAQ.created_at).all()
    staff = school.staff.order_by(Staff.name).all()
    return {
        "id": school.id,
        "name": school.name,
        "settings": {
            "assistant_enabled": school.assistant_enabled,
            "timezone": school.timezone,
            "office_hours": school.office_hours,
            "holidays": [{"date": h.date.isoformat(), "name": h.name} for h in school.holidays.all()],
            "greeting": school.greeting,
            "tone": school.tone,
            "languages": school.languages,
            "default_language": school.default_language,
        },
        "whatsapp": {
            "phone_number_id": school.phone_number_id,
            "display_number": school.whatsapp_display_number,
            "waba_id": school.waba_id,
            "access_token": decrypt(school.access_token_enc) if include_secrets else None,
            "graph_version": get_platform_settings()["meta_graph_version"],
        },
        "faqs": [
            {
                "id": f.id,
                "question": f.question,
                "answer": f.answer,
                "keywords": [k.strip() for k in (f.keywords or "").split(",") if k.strip()],
                "topic": f.topic,
                "updated_at": _iso(f.updated_at),
            }
            for f in faqs
        ],
        "staff": [
            {
                "id": s.id,
                "name": s.name,
                "role": s.role,
                "phone": s.phone,
                "email": s.email,
                "can_reply": s.can_reply,
                "notify_urgent": s.notify_urgent,
            }
            for s in staff
        ],
        "updated_at": _iso(school.updated_at),
    }


def get_school(school_id: str) -> Optional[Dict[str, Any]]:
    school = db.session.get(School, school_id)
    return school_payload(school) if school else None


def get_school_by_phone_number_id(phone_number_id: str) -> Optional[Dict[str, Any]]:
    school = School.query.filter_by(phone_number_id=phone_number_id).first()
    return school_payload(school) if school else None


def conversation_payload(c: Conversation, is_new: bool = False) -> Dict[str, Any]:
    return {
        "id": c.id,
        "school_id": c.school_id,
        "parent_phone": c.parent_phone,
        "parent_name": c.parent_name,
        "channel": c.channel,
        "status": c.status,
        "is_new": is_new,
        "last_inbound_at": _iso(c.last_inbound_at),
    }


def upsert_conversation(school_id: str, parent_phone: str, parent_name: Optional[str], channel: str) -> Dict[str, Any]:
    c = Conversation.query.filter_by(school_id=school_id, parent_phone=parent_phone).first()
    is_new = c is None
    if is_new:
        c = Conversation(school_id=school_id, parent_phone=parent_phone, parent_name=parent_name, channel=channel)
        db.session.add(c)
    else:
        if parent_name and not c.parent_name:
            c.parent_name = parent_name
        c.channel = channel
    db.session.commit()
    return conversation_payload(c, is_new=is_new)


def get_conversation(school_id: str, conversation_id: str) -> Optional[Dict[str, Any]]:
    c = Conversation.query.filter_by(school_id=school_id, id=conversation_id).first()
    return conversation_payload(c) if c else None


def set_conversation_status(school_id: str, conversation_id: str, status: str, staff_id: Optional[str] = None) -> Dict[str, Any]:
    c = Conversation.query.filter_by(school_id=school_id, id=conversation_id).first_or_404()
    c.status = status
    c.taken_over_by = staff_id if status == "taken_over" else None
    db.session.commit()
    return conversation_payload(c)


def log_message(school_id: str, conversation_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    c = Conversation.query.filter_by(school_id=school_id, id=conversation_id).first_or_404()
    now = utcnow()
    m = Message(
        conversation_id=c.id,
        school_id=school_id,
        direction=data["direction"],
        sender=data["sender"],
        staff_id=data.get("staff_id"),
        message_type=data.get("message_type", "text"),
        body=data.get("body", ""),
        wa_message_id=data.get("wa_message_id"),
        delivery_status=data.get("delivery_status", "sent"),
        info=data.get("info") or {},
        created_at=now,
    )
    db.session.add(m)
    c.last_message_at = now
    if m.direction == "inbound":
        c.last_inbound_at = now
    db.session.commit()
    return {"id": m.id, "created_at": _iso(m.created_at)}


def update_message(school_id: str, message_id: str, data: Dict[str, Any]) -> None:
    m = Message.query.filter_by(school_id=school_id, id=message_id).first_or_404()
    if "body" in data:
        m.body = data["body"]
    if "info" in data:
        m.info = {**(m.info or {}), **data["info"]}
    if "delivery_status" in data:
        m.delivery_status = data["delivery_status"]
    db.session.commit()


def create_handoff(school_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    h = Handoff(
        school_id=school_id,
        conversation_id=data["conversation_id"],
        message_id=data.get("message_id"),
        question=data["question"],
        reason=data["reason"],
        priority=data.get("priority", "normal"),
        urgent_category=data.get("urgent_category"),
        topic=data.get("topic"),
    )
    db.session.add(h)
    c = db.session.get(Conversation, data["conversation_id"])
    if c and c.status == "bot":
        c.status = "needs_staff"
    db.session.commit()
    if h.priority == "urgent":
        # In real KidzCorner this triggers push/SMS/email alerts to staff with notify_urgent.
        current_app.logger.warning("URGENT handoff %s for school %s: %s", h.id, school_id, h.question[:120])
    return {"id": h.id, "status": h.status}


def recent_messages(school_id: str, conversation_id: str, limit: int = 10):
    rows = (
        Message.query.filter_by(school_id=school_id, conversation_id=conversation_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {"id": m.id, "direction": m.direction, "sender": m.sender, "body": m.body, "created_at": _iso(m.created_at)}
        for m in reversed(rows)
    ]
