"""Data shapes exchanged with KidzCorner.

These mirror the JSON documented in docs/kidzcorner-api.md. Both the local
stand-in and the HTTP client produce these objects, so the assistant pipeline
does not care which one is in use.
"""
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional


@dataclass
class FaqItem:
    id: str
    question: str
    answer: str
    keywords: List[str]
    topic: str

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "FaqItem":
        kw = d.get("keywords") or []
        if isinstance(kw, str):
            kw = [k.strip() for k in kw.split(",") if k.strip()]
        return cls(id=d["id"], question=d["question"], answer=d["answer"], keywords=kw, topic=d.get("topic") or "general")


@dataclass
class StaffItem:
    id: str
    name: str
    role: str
    phone: Optional[str]
    email: Optional[str]
    can_reply: bool
    notify_urgent: bool

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "StaffItem":
        return cls(
            id=d["id"],
            name=d["name"],
            role=d.get("role", "staff"),
            phone=d.get("phone"),
            email=d.get("email"),
            can_reply=bool(d.get("can_reply", True)),
            notify_urgent=bool(d.get("notify_urgent", False)),
        )


@dataclass
class SchoolContext:
    id: str
    name: str
    assistant_enabled: bool
    timezone: str
    office_hours: Dict[str, List[List[str]]]
    holidays: List[Dict[str, Any]]  # [{"date": date, "name": str}]
    greeting: str
    tone: str
    languages: List[str]
    default_language: str
    phone_number_id: Optional[str]
    display_number: Optional[str]
    access_token: Optional[str]
    graph_version: Optional[str]
    faqs: List[FaqItem] = field(default_factory=list)
    staff: List[StaffItem] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "SchoolContext":
        settings = d.get("settings", {})
        wa = d.get("whatsapp", {})
        holidays = []
        for h in settings.get("holidays", []):
            hd = h["date"]
            holidays.append({"date": date.fromisoformat(hd) if isinstance(hd, str) else hd, "name": h.get("name", "")})
        return cls(
            id=d["id"],
            name=d["name"],
            assistant_enabled=bool(settings.get("assistant_enabled", True)),
            timezone=settings.get("timezone") or "UTC",
            office_hours=settings.get("office_hours") or {},
            holidays=holidays,
            greeting=settings.get("greeting") or "",
            tone=settings.get("tone") or "friendly",
            languages=settings.get("languages") or ["en"],
            default_language=settings.get("default_language") or "en",
            phone_number_id=wa.get("phone_number_id"),
            display_number=wa.get("display_number"),
            access_token=wa.get("access_token"),
            graph_version=wa.get("graph_version"),
            faqs=[FaqItem.from_dict(f) for f in d.get("faqs", [])],
            staff=[StaffItem.from_dict(s) for s in d.get("staff", [])],
        )


@dataclass
class ConversationState:
    id: str
    school_id: str
    parent_phone: str
    parent_name: Optional[str]
    channel: str
    status: str  # bot | needs_staff | taken_over
    is_new: bool
    last_inbound_at: Optional[str]

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ConversationState":
        return cls(
            id=d["id"],
            school_id=d["school_id"],
            parent_phone=d["parent_phone"],
            parent_name=d.get("parent_name"),
            channel=d.get("channel", "whatsapp"),
            status=d.get("status", "bot"),
            is_new=bool(d.get("is_new", False)),
            last_inbound_at=d.get("last_inbound_at"),
        )
