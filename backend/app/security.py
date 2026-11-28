"""Signing, verification and encryption helpers.

KidzCorner <-> Assistant requests are signed with HMAC-SHA256 (one secret per
direction) over a canonical string that covers the timestamp, a one-time nonce,
the HTTP method, the path + query and a SHA-256 of the body. Combined with HTTPS
this gives a private, encrypted and signed channel only the two apps can use.
"""
import hashlib
import hmac
import secrets
import threading
import time
from functools import wraps
from typing import Dict, Optional, Tuple

from cryptography.fernet import Fernet, InvalidToken
from flask import abort, current_app, request

SIG_HEADER = "X-KC-Signature"
TS_HEADER = "X-KC-Timestamp"
NONCE_HEADER = "X-KC-Nonce"
KEY_ID_HEADER = "X-KC-Key-Id"


# --------------------------------------------------------------------------
# HMAC request signing
# --------------------------------------------------------------------------
def canonical_string(method: str, path_with_query: str, timestamp: str, nonce: str, body: bytes) -> str:
    body_hash = hashlib.sha256(body or b"").hexdigest()
    return "\n".join([timestamp, nonce, method.upper(), path_with_query, body_hash])


def sign(secret: str, method: str, path_with_query: str, body: bytes, key_id: str = "assistant") -> Dict[str, str]:
    """Return headers to attach to an outgoing signed request."""
    ts = str(int(time.time()))
    nonce = secrets.token_hex(16)
    msg = canonical_string(method, path_with_query, ts, nonce, body)
    sig = hmac.new(secret.encode(), msg.encode(), hashlib.sha256).hexdigest()
    return {KEY_ID_HEADER: key_id, TS_HEADER: ts, NONCE_HEADER: nonce, SIG_HEADER: f"sha256={sig}"}


class _NonceCache:
    """Replay protection. Uses Redis (shared by every worker) when REDIS_URL is set, else memory."""

    def __init__(self) -> None:
        self._seen: Dict[str, float] = {}
        self._lock = threading.Lock()

    def check_and_add(self, nonce: str, ttl: int) -> bool:
        r = _redis()
        if r is not None:
            return bool(r.set(f"kc:nonce:{nonce}", 1, nx=True, ex=ttl))
        now = time.time()
        with self._lock:
            if len(self._seen) > 10000:
                self._seen = {k: v for k, v in self._seen.items() if v > now}
            exp = self._seen.get(nonce)
            if exp and exp > now:
                return False
            self._seen[nonce] = now + ttl
            return True


_nonces = _NonceCache()
_redis_client = None


def _redis():
    global _redis_client
    url = current_app.config.get("REDIS_URL") if current_app else ""
    if not url:
        return None
    if _redis_client is None:
        import redis

        _redis_client = redis.Redis.from_url(url)
    return _redis_client


def verify_signed_request(secret: str, max_age: int) -> Tuple[bool, str]:
    sig = request.headers.get(SIG_HEADER, "")
    ts = request.headers.get(TS_HEADER, "")
    nonce = request.headers.get(NONCE_HEADER, "")
    if not (sig and ts and nonce and secret):
        return False, "missing signature headers"
    try:
        ts_int = int(ts)
    except ValueError:
        return False, "bad timestamp"
    if abs(time.time() - ts_int) > max_age:
        return False, "stale timestamp"
    path = request.full_path if request.query_string else request.path
    expected = hmac.new(
        secret.encode(),
        canonical_string(request.method, path, ts, nonce, request.get_data(cache=True)).encode(),
        hashlib.sha256,
    ).hexdigest()
    provided = sig.split("=", 1)[1] if sig.startswith("sha256=") else sig
    if not hmac.compare_digest(expected, provided):
        return False, "bad signature"
    if not _nonces.check_and_add(nonce, max_age * 2):
        return False, "replayed nonce"
    return True, ""


def require_kidzcorner_signature(fn):
    """Protect endpoints that KidzCorner calls on the assistant."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        ok, why = verify_signed_request(
            current_app.config["KC_TO_ASSISTANT_SECRET"], current_app.config["SIGNATURE_MAX_AGE_SECONDS"]
        )
        if not ok:
            abort(401, description=f"Invalid KidzCorner signature: {why}")
        return fn(*args, **kwargs)

    return wrapper


def require_assistant_signature(fn):
    """Protect the mock KidzCorner API (requests signed by the assistant)."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        ok, why = verify_signed_request(
            current_app.config["ASSISTANT_TO_KC_SECRET"], current_app.config["SIGNATURE_MAX_AGE_SECONDS"]
        )
        if not ok:
            abort(401, description=f"Invalid assistant signature: {why}")
        return fn(*args, **kwargs)

    return wrapper


def require_admin_token(fn):
    """Protect the test UI API. Credentials stay on the Next.js server side.

    With ADMIN_SECRET_KEY set, every request must carry an HMAC signature made with it
    and the matching key id (X-KC-Key-Id). Without it, the legacy bearer token applies.
    """

    @wraps(fn)
    def wrapper(*args, **kwargs):
        secret = current_app.config.get("ADMIN_SECRET_KEY", "")
        if secret:
            key_id = current_app.config.get("ADMIN_KEY_ID", "")
            if not key_id or not hmac.compare_digest(request.headers.get(KEY_ID_HEADER, ""), key_id):
                abort(401, description="Unknown key id")
            ok, why = verify_signed_request(secret, current_app.config["SIGNATURE_MAX_AGE_SECONDS"])
            if not ok:
                abort(401, description=f"Invalid signature: {why}")
            return fn(*args, **kwargs)
        expected = current_app.config["ADMIN_API_TOKEN"]
        auth = request.headers.get("Authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else ""
        if not expected or not hmac.compare_digest(token, expected):
            abort(401, description="Invalid admin token")
        return fn(*args, **kwargs)

    return wrapper


# --------------------------------------------------------------------------
# Meta webhook signature
# --------------------------------------------------------------------------
def verify_meta_signature(app_secret: str, body: bytes, header_value: Optional[str]) -> bool:
    if not app_secret or not header_value or not header_value.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header_value[7:])


# --------------------------------------------------------------------------
# Encryption at rest
# --------------------------------------------------------------------------
def _fernet() -> Fernet:
    key = current_app.config.get("ENCRYPTION_KEY")
    if not key:
        raise RuntimeError("ENCRYPTION_KEY is not configured")
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        current_app.logger.error("Could not decrypt a stored credential (wrong ENCRYPTION_KEY?)")
        return None


def mask(value: Optional[str]) -> str:
    if not value:
        return ""
    return ("•" * 6) + value[-4:] if len(value) > 4 else "••••"
