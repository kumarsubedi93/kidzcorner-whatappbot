"""Sending/receiving through the official WhatsApp Business Platform (Cloud API).

``MetaCloudGateway`` talks to graph.facebook.com using the school's own number
(phone_number_id) and access token, so parents see the school's name.
``SimulatorGateway`` is used by the test chat box: nothing leaves the machine.
"""
import logging
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import requests

from ..kidzcorner.schemas import SchoolContext

log = logging.getLogger(__name__)
GRAPH = "https://graph.facebook.com"


@dataclass
class SendResult:
    ok: bool
    wa_message_id: Optional[str] = None
    error: Optional[str] = None


@dataclass
class InboundMessage:
    phone_number_id: Optional[str]
    parent_phone: str
    parent_name: Optional[str]
    message_type: str  # text | voice | other
    text: str = ""
    wa_message_id: Optional[str] = None
    media_id: Optional[str] = None
    audio_bytes: Optional[bytes] = None
    audio_mime: Optional[str] = None
    mock_transcript: Optional[str] = None  # simulator only, for testing voice without OpenAI
    raw_type: Optional[str] = None


class SimulatorGateway:
    name = "simulator"

    def send_text(self, school: SchoolContext, to: str, text: str) -> SendResult:
        return SendResult(ok=True, wa_message_id=f"sim-{uuid.uuid4()}")

    def send_template(self, school: SchoolContext, to: str, name: str, language: str = "en_US", components=None) -> SendResult:
        return SendResult(ok=True, wa_message_id=f"sim-{uuid.uuid4()}")

    def send_buttons(self, school: SchoolContext, to: str, body: str, buttons) -> SendResult:
        return SendResult(ok=True, wa_message_id=f"sim-{uuid.uuid4()}")

    def download_media(self, school: SchoolContext, media_id: str) -> Tuple[bytes, str]:
        raise RuntimeError("Simulator has no remote media")


class MetaCloudGateway:
    name = "meta"

    def __init__(self, graph_version: str = "v21.0", session=None, timeout: float = 15.0):
        self.graph_version = graph_version
        self.http = session or requests.Session()
        self.timeout = timeout

    def _headers(self, school: SchoolContext) -> Dict[str, str]:
        if not school.access_token:
            raise RuntimeError(f"School {school.name} has no WhatsApp access token configured")
        return {"Authorization": f"Bearer {school.access_token}"}

    def send_text(self, school: SchoolContext, to: str, text: str) -> SendResult:
        return self._post(school, {"to": to, "type": "text", "text": {"preview_url": False, "body": text[:4096]}})

    def send_template(self, school: SchoolContext, to: str, name: str, language: str = "en_US", components=None) -> SendResult:
        """Business-initiated message: allowed outside the 24-hour window, needs an approved template."""
        template: Dict[str, Any] = {"name": name, "language": {"code": language}}
        if components:
            template["components"] = components
        return self._post(school, {"to": to, "type": "template", "template": template})

    def send_buttons(self, school: SchoolContext, to: str, body: str, buttons) -> SendResult:
        """Interactive reply buttons (max 3, titles up to 20 characters). Only inside the 24-hour window."""
        return self._post(school, {
            "to": to,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body[:1024]},
                "action": {"buttons": [{"type": "reply", "reply": {"id": f"btn_{i}", "title": t[:20]}} for i, t in enumerate(buttons)]},
            },
        })

    def _post(self, school: SchoolContext, message: Dict[str, Any]) -> SendResult:
        if not school.phone_number_id:
            return SendResult(ok=False, error="School has no phone_number_id configured")
        try:
            resp = self.http.post(
                f"{GRAPH}/{school.graph_version or self.graph_version}/{school.phone_number_id}/messages",
                headers={**self._headers(school), "Content-Type": "application/json"},
                json={"messaging_product": "whatsapp", "recipient_type": "individual", **message},
                timeout=self.timeout,
            )
        except Exception as exc:
            log.exception("WhatsApp send failed")
            return SendResult(ok=False, error=str(exc))
        if resp.status_code >= 400:
            log.error("WhatsApp send error %s: %s", resp.status_code, resp.text[:500])
            return SendResult(ok=False, error=f"HTTP {resp.status_code}: {resp.text[:300]}")
        data = resp.json()
        msg_id = (data.get("messages") or [{}])[0].get("id")
        return SendResult(ok=True, wa_message_id=msg_id)

    def download_media(self, school: SchoolContext, media_id: str) -> Tuple[bytes, str]:
        version = school.graph_version or self.graph_version
        meta = self.http.get(f"{GRAPH}/{version}/{media_id}", headers=self._headers(school), timeout=self.timeout)
        meta.raise_for_status()
        info = meta.json()
        media = self.http.get(info["url"], headers=self._headers(school), timeout=self.timeout * 2)
        media.raise_for_status()
        return media.content, info.get("mime_type") or media.headers.get("Content-Type", "audio/ogg")


def parse_webhook(payload: Dict[str, Any]) -> List[InboundMessage]:
    """Extract parent messages from a Meta webhook payload (ignores status updates)."""
    out: List[InboundMessage] = []
    if payload.get("object") != "whatsapp_business_account":
        return out
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") != "messages":
                continue
            value = change.get("value", {})
            pnid = value.get("metadata", {}).get("phone_number_id")
            names = {c.get("wa_id"): c.get("profile", {}).get("name") for c in value.get("contacts", [])}
            for m in value.get("messages", []):
                mtype = m.get("type")
                inbound = InboundMessage(
                    phone_number_id=pnid,
                    parent_phone=m.get("from", ""),
                    parent_name=names.get(m.get("from")),
                    message_type="other",
                    wa_message_id=m.get("id"),
                    raw_type=mtype,
                )
                if mtype == "text":
                    inbound.message_type = "text"
                    inbound.text = m.get("text", {}).get("body", "")
                elif mtype == "audio":
                    inbound.message_type = "voice"
                    inbound.media_id = m.get("audio", {}).get("id")
                    inbound.audio_mime = m.get("audio", {}).get("mime_type")
                elif mtype == "button":
                    inbound.message_type = "text"
                    inbound.text = m.get("button", {}).get("text", "")
                elif mtype == "interactive":
                    inter = m.get("interactive", {})
                    reply = inter.get("button_reply") or inter.get("list_reply") or {}
                    inbound.message_type = "text"
                    inbound.text = reply.get("title", "")
                out.append(inbound)
    return out
