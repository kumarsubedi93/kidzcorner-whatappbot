"""How the assistant talks to KidzCorner.

``LocalKidzCornerClient``  - Phase 1. Uses the stand-in tables in this service's DB.
``HttpKidzCornerClient``   - Phase 2. Calls the real KidzCorner API with signed requests.

Both return the same schema objects, so switching is just KIDZCORNER_MODE=http.
"""
import json
import threading
import time
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlencode, urlparse

import requests
from flask import current_app

from ..security import sign
from . import store
from .schemas import ConversationState, SchoolContext


class KidzCornerError(RuntimeError):
    pass


class BaseKidzCornerClient:
    def get_school(self, school_id: str) -> Optional[SchoolContext]: ...
    def get_school_by_phone_number_id(self, phone_number_id: str) -> Optional[SchoolContext]: ...
    def upsert_conversation(self, school_id: str, parent_phone: str, parent_name: Optional[str], channel: str) -> ConversationState: ...
    def get_conversation(self, school_id: str, conversation_id: str) -> Optional[ConversationState]: ...
    def set_conversation_status(self, school_id: str, conversation_id: str, status: str) -> None: ...
    def log_message(self, school_id: str, conversation_id: str, data: Dict[str, Any]) -> str: ...
    def update_message(self, school_id: str, message_id: str, data: Dict[str, Any]) -> None: ...
    def create_handoff(self, school_id: str, data: Dict[str, Any]) -> str: ...
    def recent_messages(self, school_id: str, conversation_id: str, limit: int = 10) -> list: ...


class LocalKidzCornerClient(BaseKidzCornerClient):
    def get_school(self, school_id):
        d = store.get_school(school_id)
        return SchoolContext.from_dict(d) if d else None

    def get_school_by_phone_number_id(self, phone_number_id):
        d = store.get_school_by_phone_number_id(phone_number_id)
        return SchoolContext.from_dict(d) if d else None

    def upsert_conversation(self, school_id, parent_phone, parent_name, channel):
        return ConversationState.from_dict(store.upsert_conversation(school_id, parent_phone, parent_name, channel))

    def get_conversation(self, school_id, conversation_id):
        d = store.get_conversation(school_id, conversation_id)
        return ConversationState.from_dict(d) if d else None

    def set_conversation_status(self, school_id, conversation_id, status):
        store.set_conversation_status(school_id, conversation_id, status)

    def log_message(self, school_id, conversation_id, data):
        return store.log_message(school_id, conversation_id, data)["id"]

    def update_message(self, school_id, message_id, data):
        store.update_message(school_id, message_id, data)

    def create_handoff(self, school_id, data):
        return store.create_handoff(school_id, data)["id"]

    def recent_messages(self, school_id, conversation_id, limit=10):
        return store.recent_messages(school_id, conversation_id, limit)


class HttpKidzCornerClient(BaseKidzCornerClient):
    """Signed HTTPS client for the KidzCorner Assistant API (see docs)."""

    PREFIX = "/api/assistant/v1"

    def __init__(self, base_url: str, secret: str, key_id: str, timeout: float = 10.0, session=None):
        if not base_url or not secret:
            raise KidzCornerError("KIDZCORNER_BASE_URL and ASSISTANT_TO_KC_SECRET are required in http mode")
        self.base_url = base_url.rstrip("/")
        self.secret = secret
        self.key_id = key_id
        self.timeout = timeout
        self.http = session or requests.Session()

    def _call(self, method: str, path: str, params: Optional[Dict[str, Any]] = None, body: Any = None):
        path = self.PREFIX + path
        path_q = f"{path}?{urlencode(params)}" if params else path
        raw = json.dumps(body).encode() if body is not None else b""
        # Sign the full request path as the server will see it (base URL may have a prefix).
        headers = sign(self.secret, method, urlparse(self.base_url).path.rstrip("/") + path_q, raw, self.key_id)
        if body is not None:
            headers["Content-Type"] = "application/json"
        resp = self.http.request(method, self.base_url + path_q, data=raw or None, headers=headers, timeout=self.timeout)
        if resp.status_code == 404:
            return None
        if resp.status_code >= 400:
            raise KidzCornerError(f"KidzCorner {method} {path} -> {resp.status_code}: {resp.text[:300]}")
        return resp.json() if resp.content else {}

    def get_school(self, school_id):
        d = self._call("GET", f"/schools/{school_id}")
        return SchoolContext.from_dict(d) if d else None

    def get_school_by_phone_number_id(self, phone_number_id):
        d = self._call("GET", "/schools/lookup", params={"phone_number_id": phone_number_id})
        return SchoolContext.from_dict(d) if d else None

    def upsert_conversation(self, school_id, parent_phone, parent_name, channel):
        d = self._call(
            "POST",
            f"/schools/{school_id}/conversations",
            body={"parent_phone": parent_phone, "parent_name": parent_name, "channel": channel},
        )
        return ConversationState.from_dict(d)

    def get_conversation(self, school_id, conversation_id):
        d = self._call("GET", f"/schools/{school_id}/conversations/{conversation_id}")
        return ConversationState.from_dict(d) if d else None

    def set_conversation_status(self, school_id, conversation_id, status):
        self._call("PATCH", f"/schools/{school_id}/conversations/{conversation_id}", body={"status": status})

    def log_message(self, school_id, conversation_id, data):
        return self._call("POST", f"/schools/{school_id}/conversations/{conversation_id}/messages", body=data)["id"]

    def update_message(self, school_id, message_id, data):
        self._call("PATCH", f"/schools/{school_id}/messages/{message_id}", body=data)

    def create_handoff(self, school_id, data):
        return self._call("POST", f"/schools/{school_id}/handoffs", body=data)["id"]

    def recent_messages(self, school_id, conversation_id, limit=10):
        d = self._call("GET", f"/schools/{school_id}/conversations/{conversation_id}/messages", params={"limit": limit})
        return (d or {}).get("messages", [])


# --------------------------------------------------------------------------
# School cache: FAQ/settings changes must be live within one minute.
# KidzCorner can also push an invalidation event for instant updates.
# --------------------------------------------------------------------------
class SchoolCache:
    def __init__(self) -> None:
        self._by_id: Dict[str, Tuple[float, SchoolContext]] = {}
        self._pnid_to_id: Dict[str, str] = {}
        self._lock = threading.Lock()

    def get(self, school_id: str) -> Optional[SchoolContext]:
        with self._lock:
            hit = self._by_id.get(school_id)
            if hit and hit[0] > time.time():
                return hit[1]
        return None

    def get_by_pnid(self, pnid: str) -> Optional[SchoolContext]:
        with self._lock:
            sid = self._pnid_to_id.get(pnid)
        return self.get(sid) if sid else None

    def put(self, ctx: SchoolContext, ttl: int) -> None:
        with self._lock:
            self._by_id[ctx.id] = (time.time() + ttl, ctx)
            if ctx.phone_number_id:
                self._pnid_to_id[ctx.phone_number_id] = ctx.id

    def invalidate(self, school_id: Optional[str] = None) -> None:
        with self._lock:
            if school_id is None:
                self._by_id.clear()
                self._pnid_to_id.clear()
            else:
                self._by_id.pop(school_id, None)
                self._pnid_to_id = {k: v for k, v in self._pnid_to_id.items() if v != school_id}


school_cache = SchoolCache()


def get_client() -> BaseKidzCornerClient:
    cfg = current_app.config
    if cfg["KIDZCORNER_MODE"] == "http":
        client = current_app.extensions.get("kidzcorner_http_client")
        if client is None:
            client = HttpKidzCornerClient(cfg["KIDZCORNER_BASE_URL"], cfg["ASSISTANT_TO_KC_SECRET"], cfg["KIDZCORNER_KEY_ID"])
            current_app.extensions["kidzcorner_http_client"] = client
        return client
    return LocalKidzCornerClient()


def load_school(school_id: str) -> Optional[SchoolContext]:
    ctx = school_cache.get(school_id)
    if ctx:
        return ctx
    ctx = get_client().get_school(school_id)
    if ctx:
        school_cache.put(ctx, current_app.config["SCHOOL_CACHE_TTL_SECONDS"])
    return ctx


def load_school_by_pnid(phone_number_id: str) -> Optional[SchoolContext]:
    ctx = school_cache.get_by_pnid(phone_number_id)
    if ctx:
        return ctx
    ctx = get_client().get_school_by_phone_number_id(phone_number_id)
    if ctx:
        school_cache.put(ctx, current_app.config["SCHOOL_CACHE_TTL_SECONDS"])
    return ctx
