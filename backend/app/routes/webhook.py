"""Meta WhatsApp Cloud API webhook: one URL for all schools.

The school is identified by ``metadata.phone_number_id`` in the payload, so each
school's messages only ever use that school's FAQs and settings.
"""
import json
import logging

from flask import Blueprint, abort, current_app, request

from ..assistant.pipeline import handle_inbound
from ..kidzcorner.client import load_school_by_pnid
from ..platform import get_platform_settings
from ..security import verify_meta_signature
from ..whatsapp.gateway import parse_webhook

bp = Blueprint("webhook", __name__)
log = logging.getLogger(__name__)


@bp.get("/webhooks/whatsapp")
def verify():
    settings = get_platform_settings()
    if (
        request.args.get("hub.mode") == "subscribe"
        and settings["meta_verify_token"]
        and request.args.get("hub.verify_token") == settings["meta_verify_token"]
    ):
        return request.args.get("hub.challenge", ""), 200
    abort(403)


@bp.post("/webhooks/whatsapp")
def receive():
    body = request.get_data(cache=True)
    settings = get_platform_settings()
    if not verify_meta_signature(settings["meta_app_secret"], body, request.headers.get("X-Hub-Signature-256")):
        if not current_app.config["ALLOW_UNSIGNED_WEBHOOKS"]:
            abort(401)
        log.warning("Accepting UNSIGNED webhook (ALLOW_UNSIGNED_WEBHOOKS=true)")
    try:
        payload = json.loads(body or b"{}")
    except ValueError:
        abort(400)

    for msg in parse_webhook(payload):
        school = load_school_by_pnid(msg.phone_number_id or "")
        if school is None:
            log.warning("Message for unknown phone_number_id %s ignored", msg.phone_number_id)
            continue
        try:
            handle_inbound(school, msg, channel="whatsapp")
        except Exception:
            # Always 200 to Meta for a valid delivery; failures are logged and must be investigated.
            log.exception("Failed to process inbound WhatsApp message %s", msg.wa_message_id)
    return {"ok": True}, 200
