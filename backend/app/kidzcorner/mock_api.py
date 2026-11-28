"""Mock of the API that KidzCorner must expose to the assistant.

Mounted at /mock-kidzcorner/api/assistant/v1. It implements the contract in
docs/kidzcorner-api.md on top of the Phase 1 stand-in tables, so you can run the
assistant with KIDZCORNER_MODE=http against it and verify the signed protocol
end to end before the real KidzCorner endpoints exist.
"""
from flask import Blueprint, abort, jsonify, request

from ..security import require_assistant_signature
from . import store

bp = Blueprint("mock_kidzcorner", __name__, url_prefix="/mock-kidzcorner/api/assistant/v1")


def _json():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, description="JSON object body required")
    return data


@bp.get("/schools/lookup")
@require_assistant_signature
def lookup_school():
    pnid = request.args.get("phone_number_id", "")
    d = store.get_school_by_phone_number_id(pnid) if pnid else None
    if not d:
        abort(404)
    return jsonify(d)


@bp.get("/schools/<school_id>")
@require_assistant_signature
def get_school(school_id):
    d = store.get_school(school_id)
    if not d:
        abort(404)
    return jsonify(d)


@bp.post("/schools/<school_id>/conversations")
@require_assistant_signature
def upsert_conversation(school_id):
    data = _json()
    if not store.get_school(school_id):
        abort(404)
    return jsonify(
        store.upsert_conversation(school_id, data["parent_phone"], data.get("parent_name"), data.get("channel", "whatsapp"))
    )


@bp.get("/schools/<school_id>/conversations/<conversation_id>")
@require_assistant_signature
def get_conversation(school_id, conversation_id):
    d = store.get_conversation(school_id, conversation_id)
    if not d:
        abort(404)
    return jsonify(d)


@bp.patch("/schools/<school_id>/conversations/<conversation_id>")
@require_assistant_signature
def patch_conversation(school_id, conversation_id):
    data = _json()
    if data.get("status") not in ("bot", "needs_staff", "taken_over"):
        abort(400, description="invalid status")
    return jsonify(store.set_conversation_status(school_id, conversation_id, data["status"]))


@bp.post("/schools/<school_id>/conversations/<conversation_id>/messages")
@require_assistant_signature
def log_message(school_id, conversation_id):
    data = _json()
    if data.get("direction") not in ("inbound", "outbound"):
        abort(400, description="invalid direction")
    return jsonify(store.log_message(school_id, conversation_id, data)), 201


@bp.get("/schools/<school_id>/conversations/<conversation_id>/messages")
@require_assistant_signature
def list_messages(school_id, conversation_id):
    limit = min(int(request.args.get("limit", 10)), 50)
    return jsonify({"messages": store.recent_messages(school_id, conversation_id, limit)})


@bp.patch("/schools/<school_id>/messages/<message_id>")
@require_assistant_signature
def patch_message(school_id, message_id):
    store.update_message(school_id, message_id, _json())
    return jsonify({"ok": True})


@bp.post("/schools/<school_id>/handoffs")
@require_assistant_signature
def create_handoff(school_id):
    data = _json()
    for key in ("conversation_id", "question", "reason"):
        if not data.get(key):
            abort(400, description=f"{key} is required")
    return jsonify(store.create_handoff(school_id, data)), 201
