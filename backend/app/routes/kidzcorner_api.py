"""Endpoints KidzCorner calls on the assistant (all HMAC-signed by KidzCorner)."""
from flask import Blueprint, abort, jsonify, request

from ..assistant.pipeline import DeliveryError, deliver_staff_reply
from ..kidzcorner.client import load_school, school_cache
from ..security import require_kidzcorner_signature

bp = Blueprint("kidzcorner_api", __name__, url_prefix="/api/v1/kidzcorner")

EVENT_TYPES = {
    "faq.updated", "faq.deleted", "settings.updated", "staff.updated", "whatsapp.updated", "school.deleted",
    "conversation.taken_over", "conversation.released",
}


@bp.get("/health")
@require_kidzcorner_signature
def health():
    return jsonify({"ok": True, "service": "whatsapp-assistant"})


@bp.post("/messages")
@require_kidzcorner_signature
def send_staff_message():
    """Deliver a staff reply written in KidzCorner to the parent on WhatsApp."""
    data = request.get_json(silent=True) or {}
    for key in ("school_id", "conversation_id", "text"):
        if not data.get(key):
            abort(400, description=f"{key} is required")
    school = load_school(data["school_id"])
    if school is None:
        abort(404, description="Unknown school")
    try:
        result = deliver_staff_reply(school, data["conversation_id"], data["text"], data.get("staff_id"), data.get("message_id"))
    except DeliveryError as exc:
        return jsonify({"error": str(exc)}), exc.status
    return jsonify(result), (200 if result["ok"] else 502)


@bp.post("/events")
@require_kidzcorner_signature
def events():
    """KidzCorner notifies changes so they apply instantly (the 60s cache is the safety net)."""
    data = request.get_json(silent=True) or {}
    etype = data.get("type")
    if etype not in EVENT_TYPES:
        abort(400, description="unknown event type")
    if etype.startswith(("faq.", "settings.", "staff.", "whatsapp.", "school.")):
        school_cache.invalidate(data.get("school_id"))
    # conversation.* events need no action: conversation status is read live per message.
    return jsonify({"ok": True})
