"""API for the Phase 1 test UI (stands in for KidzCorner's own screens).

Protected by ADMIN_API_TOKEN, which only the Next.js server knows. Inbox actions
take the acting staff member from the ``X-Acting-Staff`` header so the
"who can reply" permission and "principal converts FAQs" rule are exercised.
"""
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from flask import Blueprint, abort, current_app, jsonify, request
from sqlalchemy import func

from ..assistant.ai import LANGUAGE_NAMES
from ..assistant.hours import describe_opening, is_office_open, next_opening
from ..assistant.pipeline import DeliveryError, deliver_staff_reply, handle_inbound
from ..extensions import db
from ..kidzcorner import store
from ..kidzcorner.client import load_school, school_cache
from ..models import FAQ, Conversation, Handoff, Holiday, Message, Parent, PlatformSettings, School, Staff, utcnow
from ..platform import get_platform_row, get_platform_settings
from ..security import decrypt, encrypt, mask, require_admin_token
from ..whatsapp.gateway import InboundMessage

bp = Blueprint("admin_api", __name__, url_prefix="/api/admin")

DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
UNANSWERED_REASONS = ("no_answer", "voice_failed", "unsupported")


@bp.before_request
@require_admin_token
def _auth():
    return None


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, description="JSON object body required")
    return data


def _iso(dt):
    return dt.isoformat() if dt else None


def _school_or_404(school_id: str) -> School:
    school = db.session.get(School, school_id)
    if not school:
        abort(404, description="School not found")
    return school


def _touch(school_id: str):
    """Equivalent of KidzCorner sending a *.updated event: assistant picks it up instantly."""
    school_cache.invalidate(school_id)


def _acting_staff(school_id: str, require_reply: bool = False, require_principal: bool = False):
    staff_id = request.headers.get("X-Acting-Staff", "")
    staff = Staff.query.filter_by(id=staff_id, school_id=school_id).first() if staff_id else None
    if (require_reply or require_principal) and staff is None:
        abort(403, description="Choose which staff member you are acting as (top right).")
    if require_reply and not staff.can_reply:
        abort(403, description=f"{staff.name} is not allowed to view or reply to the WhatsApp inbox.")
    if require_principal and staff.role != "principal":
        abort(403, description="Only the principal can turn unanswered questions into FAQs.")
    return staff


def _validate_office_hours(value):
    if not isinstance(value, dict):
        abort(400, description="office_hours must be an object")
    clean = {}
    for day in DAY_KEYS:
        slots = value.get(day, [])
        if not isinstance(slots, list):
            abort(400, description=f"office_hours.{day} must be a list")
        out = []
        for slot in slots:
            if not (isinstance(slot, list) and len(slot) == 2 and all(isinstance(t, str) and TIME_RE.match(t) for t in slot)):
                abort(400, description=f"office_hours.{day}: use [\"HH:MM\", \"HH:MM\"]")
            if slot[0] >= slot[1]:
                abort(400, description=f"office_hours.{day}: start must be before end")
            out.append(slot)
        clean[day] = out
    return clean


def school_json(s: School):
    token = decrypt(s.access_token_enc)
    open_now = is_office_open(s.timezone, s.office_hours, [{"date": h.date} for h in s.holidays])
    return {
        "id": s.id,
        "name": s.name,
        "assistant_enabled": s.assistant_enabled,
        "timezone": s.timezone,
        "office_hours": s.office_hours,
        "greeting": s.greeting,
        "tone": s.tone,
        "languages": s.languages,
        "default_language": s.default_language,
        "whatsapp": {
            "display_number": s.whatsapp_display_number,
            "phone_number_id": s.phone_number_id,
            "waba_id": s.waba_id,
            "access_token_set": bool(token),
            "access_token_masked": mask(token),
        },
        "office_open_now": open_now,
        "next_opening": None if open_now else describe_opening(
            next_opening(s.timezone, s.office_hours, [{"date": h.date} for h in s.holidays])
        ),
        "counts": {
            "faqs": s.faqs.count(),
            "open_handoffs": Handoff.query.filter_by(school_id=s.id, status="open").count(),
        },
        "created_at": _iso(s.created_at),
    }


def faq_json(f: FAQ):
    return {"id": f.id, "question": f.question, "answer": f.answer, "keywords": f.keywords, "topic": f.topic,
            "enabled": f.enabled, "updated_at": _iso(f.updated_at)}


def staff_json(s: Staff):
    return {"id": s.id, "name": s.name, "email": s.email, "phone": s.phone, "role": s.role,
            "can_reply": s.can_reply, "notify_urgent": s.notify_urgent}


def parent_json(p: Parent):
    return {"id": p.id, "school_id": p.school_id, "name": p.name, "phone": p.phone, "child_name": p.child_name,
            "child_class": p.child_class, "updated_at": _iso(p.updated_at),
            "enrol_status": p.enrol_status or "none", "child_age": p.child_age, "address": p.address, "email": p.email,
            "opted_out": bool(p.opted_out), "enrol_updated_at": _iso(p.enrol_updated_at)}


def message_json(m: Message):
    return {"id": m.id, "direction": m.direction, "sender": m.sender, "staff_id": m.staff_id,
            "message_type": m.message_type, "body": m.body, "delivery_status": m.delivery_status,
            "info": m.info or {}, "created_at": _iso(m.created_at)}


def conversation_json(c: Conversation, with_last=True):
    d = {"id": c.id, "school_id": c.school_id, "parent_phone": c.parent_phone, "parent_name": c.parent_name,
         "channel": c.channel, "status": c.status, "taken_over_by": c.taken_over_by,
         "last_message_at": _iso(c.last_message_at), "last_inbound_at": _iso(c.last_inbound_at)}
    if with_last:
        last = c.messages.order_by(Message.created_at.desc()).first()
        d["last_message"] = message_json(last) if last else None
        d["open_handoffs"] = Handoff.query.filter_by(conversation_id=c.id, status="open").count()
        d["urgent_open"] = Handoff.query.filter_by(conversation_id=c.id, status="open", priority="urgent").count() > 0
    return d


def handoff_json(h: Handoff):
    return {"id": h.id, "conversation_id": h.conversation_id, "question": h.question, "reason": h.reason,
            "priority": h.priority, "urgent_category": h.urgent_category, "topic": h.topic, "status": h.status,
            "faq_id": h.faq_id, "created_at": _iso(h.created_at), "resolved_at": _iso(h.resolved_at),
            "parent_phone": h.conversation.parent_phone if h.conversation else None,
            "parent_name": h.conversation.parent_name if h.conversation else None}


# --------------------------------------------------------------------------
# meta
# --------------------------------------------------------------------------
@bp.get("/meta")
def meta():
    settings = get_platform_settings()
    return jsonify({
        "languages": LANGUAGE_NAMES,
        "engine": "openai" if settings["openai_api_key"] else "keyword",
        "kidzcorner_mode": current_app.config["KIDZCORNER_MODE"],
        "whatsapp_mode": current_app.config["WHATSAPP_MODE"],
    })


# --------------------------------------------------------------------------
# platform credentials
# --------------------------------------------------------------------------
@bp.get("/platform")
def get_platform():
    row = get_platform_row()
    s = get_platform_settings()
    return jsonify({
        "openai_api_key_set": bool(s["openai_api_key"]),
        "openai_api_key_masked": mask(s["openai_api_key"]),
        "openai_model": s["openai_model"],
        "openai_transcribe_model": s["openai_transcribe_model"],
        "meta_app_secret_set": bool(s["meta_app_secret"]),
        "meta_verify_token": s["meta_verify_token"],
        "meta_graph_version": s["meta_graph_version"],
        "source": {"openai_api_key": "database" if row.openai_api_key_enc else ("env" if s["openai_api_key"] else None)},
    })


@bp.put("/platform")
def put_platform():
    data = _body()
    row: PlatformSettings = get_platform_row()
    if "openai_api_key" in data:
        row.openai_api_key_enc = encrypt(data["openai_api_key"].strip()) if data["openai_api_key"] else None
    if "meta_app_secret" in data:
        row.meta_app_secret_enc = encrypt(data["meta_app_secret"].strip()) if data["meta_app_secret"] else None
    for key in ("openai_model", "openai_transcribe_model", "meta_verify_token", "meta_graph_version"):
        if key in data:
            setattr(row, key, (data[key] or "").strip() or None)
    db.session.commit()
    school_cache.invalidate()
    return get_platform()


# --------------------------------------------------------------------------
# schools & settings
# --------------------------------------------------------------------------
@bp.get("/schools")
def list_schools():
    return jsonify([school_json(s) for s in School.query.order_by(School.created_at).all()])


@bp.post("/schools")
def create_school():
    data = _body()
    if not (data.get("name") or "").strip():
        abort(400, description="name is required")
    s = School(name=data["name"].strip())
    db.session.add(s)
    db.session.commit()
    return jsonify(school_json(s)), 201


@bp.get("/schools/<school_id>")
def get_school(school_id):
    return jsonify(school_json(_school_or_404(school_id)))


@bp.put("/schools/<school_id>")
def update_school(school_id):
    s = _school_or_404(school_id)
    data = _body()
    if "name" in data:
        if not data["name"].strip():
            abort(400, description="name cannot be empty")
        s.name = data["name"].strip()
    for key in ("assistant_enabled",):
        if key in data:
            s.assistant_enabled = bool(data[key])
    if "timezone" in data:
        from zoneinfo import ZoneInfo

        try:
            ZoneInfo(data["timezone"])
        except Exception:
            abort(400, description="Unknown timezone")
        s.timezone = data["timezone"]
    if "office_hours" in data:
        s.office_hours = _validate_office_hours(data["office_hours"])
    if "greeting" in data:
        s.greeting = (data["greeting"] or "").strip()
    if "tone" in data:
        if data["tone"] not in ("friendly", "formal"):
            abort(400, description="tone must be friendly or formal")
        s.tone = data["tone"]
    if "languages" in data:
        langs = [l for l in data["languages"] if isinstance(l, str) and l]
        if not langs:
            abort(400, description="choose at least one language")
        s.languages = langs
    if "default_language" in data:
        s.default_language = data["default_language"]
    if s.default_language not in s.languages:
        s.languages = [s.default_language] + list(s.languages)

    wa = data.get("whatsapp") or {}
    if "display_number" in wa:
        s.whatsapp_display_number = (wa["display_number"] or "").strip() or None
    if "phone_number_id" in wa:
        pnid = (wa["phone_number_id"] or "").strip() or None
        if pnid and School.query.filter(School.phone_number_id == pnid, School.id != s.id).first():
            abort(409, description="This WhatsApp phone_number_id is already connected to another school")
        s.phone_number_id = pnid
    if "waba_id" in wa:
        s.waba_id = (wa["waba_id"] or "").strip() or None
    if wa.get("access_token"):
        s.access_token_enc = encrypt(wa["access_token"].strip())
    if wa.get("clear_access_token"):
        s.access_token_enc = None
    db.session.commit()
    _touch(s.id)
    return jsonify(school_json(s))


@bp.delete("/schools/<school_id>")
def delete_school(school_id):
    s = _school_or_404(school_id)
    db.session.delete(s)
    db.session.commit()
    _touch(school_id)
    return "", 204


# --------------------------------------------------------------------------
# holidays
# --------------------------------------------------------------------------
@bp.get("/schools/<school_id>/holidays")
def list_holidays(school_id):
    _school_or_404(school_id)
    rows = Holiday.query.filter_by(school_id=school_id).order_by(Holiday.date).all()
    return jsonify([{"id": h.id, "date": h.date.isoformat(), "name": h.name} for h in rows])


@bp.post("/schools/<school_id>/holidays")
def add_holiday(school_id):
    _school_or_404(school_id)
    data = _body()
    try:
        d = date.fromisoformat(data.get("date", ""))
    except ValueError:
        abort(400, description="date must be YYYY-MM-DD")
    h = Holiday(school_id=school_id, date=d, name=(data.get("name") or "Holiday").strip())
    db.session.add(h)
    db.session.commit()
    _touch(school_id)
    return jsonify({"id": h.id, "date": h.date.isoformat(), "name": h.name}), 201


@bp.delete("/holidays/<holiday_id>")
def delete_holiday(holiday_id):
    h = db.session.get(Holiday, holiday_id) or abort(404)
    sid = h.school_id
    db.session.delete(h)
    db.session.commit()
    _touch(sid)
    return "", 204


# --------------------------------------------------------------------------
# staff
# --------------------------------------------------------------------------
@bp.get("/schools/<school_id>/staff")
def list_staff(school_id):
    _school_or_404(school_id)
    return jsonify([staff_json(s) for s in Staff.query.filter_by(school_id=school_id).order_by(Staff.name).all()])


def _apply_staff(s: Staff, data):
    for key in ("name", "email", "phone"):
        if key in data:
            setattr(s, key, (data[key] or "").strip() or None)
    if "role" in data:
        if data["role"] not in ("principal", "staff"):
            abort(400, description="role must be principal or staff")
        s.role = data["role"]
    for key in ("can_reply", "notify_urgent"):
        if key in data:
            setattr(s, key, bool(data[key]))
    if not s.name:
        abort(400, description="name is required")


@bp.post("/schools/<school_id>/staff")
def add_staff(school_id):
    _school_or_404(school_id)
    s = Staff(school_id=school_id, name="")
    _apply_staff(s, _body())
    db.session.add(s)
    db.session.commit()
    _touch(school_id)
    return jsonify(staff_json(s)), 201


@bp.put("/staff/<staff_id>")
def update_staff(staff_id):
    s = db.session.get(Staff, staff_id) or abort(404)
    _apply_staff(s, _body())
    db.session.commit()
    _touch(s.school_id)
    return jsonify(staff_json(s))


@bp.delete("/staff/<staff_id>")
def delete_staff(staff_id):
    s = db.session.get(Staff, staff_id) or abort(404)
    sid = s.school_id
    db.session.delete(s)
    db.session.commit()
    _touch(sid)
    return "", 204


# --------------------------------------------------------------------------
# parents (demo stand-in: KidzCorner owns the parent list in Phase 2)
# --------------------------------------------------------------------------
PHONE_RE = re.compile(r"^\d{8,15}$")


def _clean_phone(raw) -> str:
    return re.sub(r"[\s()+\-.]", "", str(raw or ""))


@bp.get("/schools/<school_id>/parents")
def list_parents(school_id):
    _school_or_404(school_id)
    return jsonify([parent_json(p) for p in Parent.query.filter_by(school_id=school_id).order_by(Parent.name).all()])


def _apply_parent(p: Parent, data):
    if "name" in data:
        p.name = (data["name"] or "").strip()
    if "phone" in data:
        p.phone = _clean_phone(data["phone"])
    for key in ("child_name", "child_class"):
        if key in data:
            setattr(p, key, (data[key] or "").strip() or None)
    if not p.name:
        abort(400, description="Parent name is required")
    if not PHONE_RE.match(p.phone or ""):
        abort(400, description="Phone must be a WhatsApp number with country code, 8-15 digits (e.g. 9779843599635)")
    clash = Parent.query.filter(Parent.school_id == p.school_id, Parent.phone == p.phone, Parent.id != p.id).first()
    if clash:
        abort(409, description=f"{clash.name} already uses this number at this school")


@bp.post("/schools/<school_id>/parents")
def add_parent(school_id):
    _school_or_404(school_id)
    p = Parent(school_id=school_id, name="", phone="")
    _apply_parent(p, _body())
    db.session.add(p)
    db.session.commit()
    return jsonify(parent_json(p)), 201


@bp.put("/parents/<parent_id>")
def update_parent(parent_id):
    p = db.session.get(Parent, parent_id) or abort(404)
    _apply_parent(p, _body())
    db.session.commit()
    return jsonify(parent_json(p))


@bp.delete("/parents/<parent_id>")
def delete_parent(parent_id):
    p = db.session.get(Parent, parent_id) or abort(404)
    db.session.delete(p)
    db.session.commit()
    return "", 204


@bp.post("/parents/<parent_id>/greeting")
def send_parent_greeting(parent_id):
    """Send the school's greeting to a parent on real WhatsApp.

    Within 24 hours of the parent's last message the greeting goes as text. Otherwise WhatsApp
    only allows an approved template, so the configured greeting template is sent instead.
    """
    from ..assistant.pipeline import WHATSAPP_SESSION_WINDOW, gateway_for
    from ..kidzcorner.client import get_client

    p = db.session.get(Parent, parent_id) or abort(404)
    school = load_school(p.school_id)
    if not school.access_token or not school.phone_number_id or str(school.phone_number_id).startswith("SIM-"):
        abort(409, description="This school has no WhatsApp number connected. Add the phone number ID and access token in Settings.")

    kc = get_client()
    conv = kc.upsert_conversation(school.id, p.phone, p.name, "whatsapp")
    within_window = False
    if conv.last_inbound_at:
        last = datetime.fromisoformat(conv.last_inbound_at)
        last = last if last.tzinfo else last.replace(tzinfo=timezone.utc)
        within_window = datetime.now(timezone.utc) - last <= WHATSAPP_SESSION_WINDOW

    gateway = gateway_for("whatsapp", school)
    if within_window or current_app.config["WHATSAPP_MODE"] == "dev":
        mode, body = "text", school.greeting
        result = gateway.send_text(school, p.phone, body)
    else:
        tpl = current_app.config["WHATSAPP_GREETING_TEMPLATE"]
        mode, body = "template", f"[template: {tpl}] {school.greeting}"
        result = gateway.send_template(school, p.phone, tpl, current_app.config["WHATSAPP_GREETING_TEMPLATE_LANG"])

    kc.log_message(school.id, conv.id, {
        "direction": "outbound", "sender": "assistant", "message_type": "text", "body": body,
        "wa_message_id": result.wa_message_id, "delivery_status": "sent" if result.ok else "failed",
        "info": {"kind": "greeting", "mode": mode, **({"error": result.error} if result.error else {})},
    })
    status = 200 if result.ok else 502
    return jsonify({"ok": result.ok, "mode": mode, "conversation_id": conv.id,
                    "wa_message_id": result.wa_message_id, "error": result.error}), status


@bp.post("/parents/<parent_id>/enrolment-invite")
def send_enrolment_invite(parent_id):
    """Invite a parent to enrol their child.

    channel "simulator" posts it into the test chat. On WhatsApp, inside the 24-hour window it goes
    as an interactive message with three reply buttons; otherwise as the approved Marketing template
    (ENROLMENT_INVITE_TEMPLATE), whose quick-reply buttons carry the same titles.
    """
    from ..assistant import enrolment
    from ..assistant.pipeline import WHATSAPP_SESSION_WINDOW, gateway_for
    from ..kidzcorner.client import get_client

    p = db.session.get(Parent, parent_id) or abort(404)
    if p.opted_out:
        abort(409, description=f"{p.name} opted out of promotional messages.")
    school = load_school(p.school_id)
    data = request.get_json(silent=True) or {}
    connected = bool(school.access_token and school.phone_number_id and not str(school.phone_number_id).startswith("SIM-"))
    channel = data.get("channel") or ("whatsapp" if connected else "simulator")
    if channel not in ("whatsapp", "simulator"):
        abort(400, description="channel must be whatsapp or simulator")
    if channel == "whatsapp" and not connected:
        abort(409, description="This school has no WhatsApp number connected. Add the phone number ID and access token in Settings.")

    kc = get_client()
    conv = kc.upsert_conversation(school.id, p.phone, p.name, channel)
    within_window = channel == "simulator"
    if not within_window and conv.last_inbound_at:
        last = datetime.fromisoformat(conv.last_inbound_at)
        last = last if last.tzinfo else last.replace(tzinfo=timezone.utc)
        within_window = datetime.now(timezone.utc) - last <= WHATSAPP_SESSION_WINDOW

    text = enrolment.invite_text(school.name, p.name)
    gateway = gateway_for(channel, school)
    if channel == "whatsapp" and current_app.config["WHATSAPP_MODE"] == "dev":
        mode, text = "text", enrolment.invite_text_plain(school.name, p.name)
        result = gateway.send_text(school, p.phone, text)
    elif within_window:
        mode = "buttons"
        result = gateway.send_buttons(school, p.phone, text, enrolment.BUTTONS)
        if not result.ok and "131037" in (result.error or ""):
            # Number's display name not approved yet: Meta refuses interactive messages, plain text still works.
            mode, text = "text", enrolment.invite_text_plain(school.name, p.name)
            result = gateway.send_text(school, p.phone, text)
    else:
        mode = "template"
        first = (p.name or "").split(" ")[0] or "there"
        components = [
            {"type": "header", "parameters": [{"type": "text", "text": school.name}]},
            {"type": "body", "parameters": [{"type": "text", "text": first}, {"type": "text", "text": school.name}]},
        ]
        result = gateway.send_template(school, p.phone, current_app.config["ENROLMENT_INVITE_TEMPLATE"],
                                       current_app.config["ENROLMENT_TEMPLATE_LANG"], components)

    kc.log_message(school.id, conv.id, {
        "direction": "outbound", "sender": "assistant", "message_type": "text",
        "body": text if mode == "text" else f"{text}\n\n[ {' | '.join(enrolment.BUTTONS)} ]",
        "wa_message_id": result.wa_message_id, "delivery_status": "sent" if result.ok else "failed",
        "info": {"kind": "enrolment_invite", "mode": mode, **({"error": result.error} if result.error else {})},
    })
    if result.ok:
        p.enrol_status = "invited"
        p.enrol_updated_at = utcnow()
        db.session.commit()
    return jsonify({"ok": result.ok, "mode": mode, "channel": channel, "conversation_id": conv.id,
                    "wa_message_id": result.wa_message_id, "error": result.error}), (200 if result.ok else 502)


# --------------------------------------------------------------------------
# FAQs
# --------------------------------------------------------------------------
@bp.get("/schools/<school_id>/faqs")
def list_faqs(school_id):
    _school_or_404(school_id)
    q = FAQ.query.filter_by(school_id=school_id)
    if request.args.get("q"):
        like = f"%{request.args['q']}%"
        q = q.filter(FAQ.question.ilike(like) | FAQ.answer.ilike(like) | FAQ.keywords.ilike(like))
    return jsonify([faq_json(f) for f in q.order_by(FAQ.topic, FAQ.created_at).all()])


def _apply_faq(f: FAQ, data):
    for key in ("question", "answer", "keywords", "topic"):
        if key in data:
            setattr(f, key, (data[key] or "").strip())
    if "enabled" in data:
        f.enabled = bool(data["enabled"])
    if not f.question or not f.answer:
        abort(400, description="question and answer are required")
    f.topic = (f.topic or "general").lower()


@bp.post("/schools/<school_id>/faqs")
def add_faq(school_id):
    _school_or_404(school_id)
    f = FAQ(school_id=school_id, question="", answer="")
    _apply_faq(f, _body())
    db.session.add(f)
    db.session.commit()
    _touch(school_id)
    return jsonify(faq_json(f)), 201


@bp.put("/faqs/<faq_id>")
def update_faq(faq_id):
    f = db.session.get(FAQ, faq_id) or abort(404)
    _apply_faq(f, _body())
    db.session.commit()
    _touch(f.school_id)
    return jsonify(faq_json(f))


@bp.delete("/faqs/<faq_id>")
def delete_faq(faq_id):
    f = db.session.get(FAQ, faq_id) or abort(404)
    sid = f.school_id
    db.session.delete(f)
    db.session.commit()
    _touch(sid)
    return "", 204


# --------------------------------------------------------------------------
# Inbox
# --------------------------------------------------------------------------
@bp.get("/schools/<school_id>/conversations")
def list_conversations(school_id):
    _school_or_404(school_id)
    _acting_staff(school_id, require_reply=True)
    q = Conversation.query.filter_by(school_id=school_id)
    status = request.args.get("status")
    if status in ("bot", "needs_staff", "taken_over"):
        q = q.filter_by(status=status)
    return jsonify([conversation_json(c) for c in q.order_by(Conversation.last_message_at.desc()).limit(200).all()])


def _conversation_or_404(conversation_id: str) -> Conversation:
    c = db.session.get(Conversation, conversation_id)
    if not c:
        abort(404, description="Conversation not found")
    return c


@bp.get("/conversations/<conversation_id>")
def get_conversation(conversation_id):
    c = _conversation_or_404(conversation_id)
    # The simulator (parent's view) passes ?as=parent and does not need staff permission.
    if request.args.get("as") != "parent":
        _acting_staff(c.school_id, require_reply=True)
    msgs = c.messages.order_by(Message.created_at).all()
    staff_names = {s.id: s.name for s in Staff.query.filter_by(school_id=c.school_id).all()}
    out = conversation_json(c)
    out["messages"] = [{**message_json(m), "staff_name": staff_names.get(m.staff_id)} for m in msgs]
    out["handoffs"] = [handoff_json(h) for h in Handoff.query.filter_by(conversation_id=c.id).order_by(Handoff.created_at).all()]
    out["taken_over_by_name"] = staff_names.get(c.taken_over_by)
    return jsonify(out)


@bp.post("/conversations/<conversation_id>/reply")
def reply(conversation_id):
    c = _conversation_or_404(conversation_id)
    staff = _acting_staff(c.school_id, require_reply=True)
    text = (_body().get("text") or "").strip()
    if not text:
        abort(400, description="text is required")
    school = load_school(c.school_id)
    # KidzCorner side: store the staff message first, then ask the assistant to deliver it.
    msg = store.log_message(c.school_id, c.id, {
        "direction": "outbound", "sender": "staff", "staff_id": staff.id, "message_type": "text", "body": text,
        "delivery_status": "sending", "info": {"kind": "staff_reply"},
    })
    try:
        result = deliver_staff_reply(school, c.id, text, staff.id, message_id=msg["id"])
    except DeliveryError as exc:
        store.update_message(c.school_id, msg["id"], {"delivery_status": "failed", "info": {"error": str(exc)}})
        return jsonify({"error": str(exc)}), exc.status
    now = utcnow()
    for h in Handoff.query.filter_by(conversation_id=c.id, status="open").all():
        h.status, h.resolved_at = "replied", now
    if c.status == "needs_staff":
        c.status = "bot"
    db.session.commit()
    return jsonify(result), (200 if result["ok"] else 502)


@bp.post("/conversations/<conversation_id>/takeover")
def takeover(conversation_id):
    c = _conversation_or_404(conversation_id)
    staff = _acting_staff(c.school_id, require_reply=True)
    store.set_conversation_status(c.school_id, c.id, "taken_over", staff.id)
    return jsonify(conversation_json(_conversation_or_404(conversation_id)))


@bp.post("/conversations/<conversation_id>/release")
def release(conversation_id):
    c = _conversation_or_404(conversation_id)
    _acting_staff(c.school_id, require_reply=True)
    store.set_conversation_status(c.school_id, c.id, "bot")
    return jsonify(conversation_json(_conversation_or_404(conversation_id)))


@bp.delete("/conversations/<conversation_id>")
def delete_conversation(conversation_id):
    c = _conversation_or_404(conversation_id)
    db.session.delete(c)
    db.session.commit()
    return "", 204


# --------------------------------------------------------------------------
# Unanswered questions / handoffs
# --------------------------------------------------------------------------
@bp.get("/schools/<school_id>/handoffs")
def list_handoffs(school_id):
    _school_or_404(school_id)
    q = Handoff.query.filter_by(school_id=school_id)
    if request.args.get("kind") == "unanswered":
        q = q.filter(Handoff.reason.in_(UNANSWERED_REASONS))
    elif request.args.get("kind") == "urgent":
        q = q.filter_by(priority="urgent")
    status = request.args.get("status")
    if status:
        q = q.filter(Handoff.status.in_(status.split(",")))
    return jsonify([handoff_json(h) for h in q.order_by(Handoff.created_at.desc()).limit(500).all()])


@bp.post("/handoffs/<handoff_id>/convert")
def convert_handoff(handoff_id):
    h = db.session.get(Handoff, handoff_id) or abort(404)
    _acting_staff(h.school_id, require_principal=True)
    data = _body()
    f = FAQ(school_id=h.school_id, question="", answer="")
    _apply_faq(f, {"question": data.get("question") or h.question, "answer": data.get("answer"),
                   "keywords": data.get("keywords", ""), "topic": data.get("topic") or h.topic or "general"})
    db.session.add(f)
    db.session.flush()
    h.status, h.faq_id, h.resolved_at = "converted", f.id, utcnow()
    db.session.commit()
    _touch(h.school_id)
    return jsonify({"handoff": handoff_json(h), "faq": faq_json(f)}), 201


@bp.post("/handoffs/<handoff_id>/dismiss")
def dismiss_handoff(handoff_id):
    h = db.session.get(Handoff, handoff_id) or abort(404)
    h.status, h.resolved_at = "dismissed", utcnow()
    db.session.commit()
    return jsonify(handoff_json(h))


# --------------------------------------------------------------------------
# Reports
# --------------------------------------------------------------------------
@bp.get("/schools/<school_id>/reports")
def reports(school_id):
    _school_or_404(school_id)
    days = max(1, min(int(request.args.get("days", 30)), 365))
    since = datetime.now(timezone.utc) - timedelta(days=days)

    inbound = Message.query.filter(Message.school_id == school_id, Message.direction == "inbound",
                                   Message.created_at >= since).all()
    decisions = Counter((m.info or {}).get("decision", "unknown") for m in inbound)
    topics = Counter(
        (m.info or {}).get("topic") for m in inbound
        if (m.info or {}).get("topic") and (m.info or {}).get("decision") not in ("greeting", "thanks")
    )
    handoffs = Handoff.query.filter(Handoff.school_id == school_id, Handoff.created_at >= since).all()
    by_reason = Counter(h.reason for h in handoffs)

    per_day = Counter()
    for m in inbound:
        created = m.created_at if m.created_at.tzinfo else m.created_at.replace(tzinfo=timezone.utc)
        per_day[created.date().isoformat()] += 1
    today = datetime.now(timezone.utc).date()
    series = [{"date": (today - timedelta(days=i)).isoformat(), "questions": per_day.get((today - timedelta(days=i)).isoformat(), 0)}
              for i in range(min(days, 30) - 1, -1, -1)]

    conversations = db.session.query(func.count(Conversation.id)).filter(Conversation.school_id == school_id).scalar()
    return jsonify({
        "days": days,
        "total_questions": len(inbound),
        "answered_by_assistant": decisions.get("answered", 0),
        "small_talk": decisions.get("greeting", 0) + decisions.get("thanks", 0),
        "passed_to_staff": len(handoffs),
        "urgent": by_reason.get("urgent", 0),
        "handoffs_by_reason": dict(by_reason),
        "top_topics": [{"topic": t, "count": c} for t, c in topics.most_common(10)],
        "per_day": series,
        "conversations": conversations,
        "parents": conversations,
    })


# --------------------------------------------------------------------------
# Simulator: pretend to be a parent messaging the school's WhatsApp number
# --------------------------------------------------------------------------
@bp.post("/schools/<school_id>/simulator/messages")
def simulate(school_id):
    _school_or_404(school_id)
    school = load_school(school_id)
    if request.content_type and request.content_type.startswith("multipart/form-data"):
        form = request.form
        audio = request.files.get("audio")
        msg = InboundMessage(
            phone_number_id=school.phone_number_id,
            parent_phone=form.get("parent_phone", "").strip(),
            parent_name=form.get("parent_name") or None,
            message_type="voice",
            audio_bytes=audio.read() if audio else None,
            audio_mime=audio.mimetype if audio else None,
            mock_transcript=form.get("mock_transcript") or None,
            wa_message_id=f"sim-in-{datetime.now().timestamp()}",
        )
    else:
        data = _body()
        kind = data.get("type", "text")
        msg = InboundMessage(
            phone_number_id=school.phone_number_id,
            parent_phone=(data.get("parent_phone") or "").strip(),
            parent_name=data.get("parent_name") or None,
            message_type="text" if kind == "text" else "other",
            raw_type=None if kind == "text" else kind,
            text=data.get("text", ""),
            wa_message_id=f"sim-in-{datetime.now().timestamp()}",
        )
        if kind == "text" and not msg.text.strip():
            abort(400, description="text is required")
    msg.parent_phone = msg.parent_phone.lstrip("+").replace(" ", "")
    if not re.match(r"^\d{6,15}$", msg.parent_phone):
        abort(400, description="parent_phone must be 6-15 digits")
    outcome = handle_inbound(school, msg, channel="simulator")
    return jsonify(outcome.to_dict())
