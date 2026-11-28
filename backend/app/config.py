import os
from urllib.parse import quote_plus, urlencode


def _bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def _database_url() -> str:
    """DATABASE_URL wins; otherwise build a PostgreSQL URL from DB_* parts."""
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        return url
    host = os.getenv("DB_HOST", "").strip()
    if not host:
        return "sqlite:///local-dev.db"
    user = quote_plus(os.getenv("DB_USER", ""))
    password = quote_plus(os.getenv("DB_PASSWORD", ""))
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "postgres")
    params = {"sslmode": os.getenv("DB_SSLMODE", "require")}
    if os.getenv("DB_SSLROOTCERT"):
        params["sslrootcert"] = os.getenv("DB_SSLROOTCERT")
    # Optional: connect to this IP while still verifying TLS against DB_HOST
    # (useful while a new hostname's DNS is still propagating).
    if os.getenv("DB_HOSTADDR", "").strip():
        params["hostaddr"] = os.getenv("DB_HOSTADDR").strip()
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{name}?{urlencode(params)}"


class Config:
    # --- Core -------------------------------------------------------------
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-change-me")
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Fernet key used to encrypt credentials (WhatsApp tokens, OpenAI key) at rest.
    ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "")

    # --- Test/admin UI ----------------------------------------------------
    # The Next.js test UI sends this token (server-side) to reach /api/admin/*.
    ADMIN_API_TOKEN = os.getenv("ADMIN_API_TOKEN", "")
    # Production: the Next.js server signs every admin request with HMAC-SHA256.
    # When ADMIN_SECRET_KEY is set, the bearer token above is no longer accepted.
    ADMIN_KEY_ID = os.getenv("ADMIN_KEY_ID", "")
    ADMIN_SECRET_KEY = os.getenv("ADMIN_SECRET_KEY", "")

    # Shared state for several app instances (replay protection, rate limits). Empty = in-memory.
    REDIS_URL = os.getenv("REDIS_URL", "")
    # Flask-Limiter, per client IP
    RATELIMIT_ENABLED = os.getenv("RATELIMIT_ENABLED", "true").lower() == "true"
    RATELIMIT_DEFAULT = os.getenv("RATELIMIT_DEFAULT", "300 per minute")
    RATELIMIT_WEBHOOK = os.getenv("RATELIMIT_WEBHOOK", "600 per minute")
    # Number of reverse proxies in front of the app (nginx = 1) so the real client IP is used.
    TRUSTED_PROXIES = int(os.getenv("TRUSTED_PROXIES", "0"))

    # --- KidzCorner connection -------------------------------------------
    # "local"  -> Phase 1: the assistant's own DB acts as a stand-in for KidzCorner.
    # "http"   -> Phase 2: talk to the real KidzCorner API over signed HTTPS.
    KIDZCORNER_MODE = os.getenv("KIDZCORNER_MODE", "local")
    KIDZCORNER_BASE_URL = os.getenv("KIDZCORNER_BASE_URL", "")
    KIDZCORNER_KEY_ID = os.getenv("KIDZCORNER_KEY_ID", "assistant")
    # Secret the assistant uses to sign requests it sends TO KidzCorner.
    ASSISTANT_TO_KC_SECRET = os.getenv("ASSISTANT_TO_KC_SECRET", "")
    # Secret KidzCorner uses to sign requests it sends TO the assistant.
    KC_TO_ASSISTANT_SECRET = os.getenv("KC_TO_ASSISTANT_SECRET", "")
    SIGNATURE_MAX_AGE_SECONDS = int(os.getenv("SIGNATURE_MAX_AGE_SECONDS", "300"))

    # How long school FAQs/settings are cached (spec: changes live within 1 minute).
    SCHOOL_CACHE_TTL_SECONDS = int(os.getenv("SCHOOL_CACHE_TTL_SECONDS", "60"))

    # --- Meta / WhatsApp (env fallbacks; can also be set in the Platform UI) --
    META_APP_SECRET = os.getenv("META_APP_SECRET", "")
    META_VERIFY_TOKEN = os.getenv("META_VERIFY_TOKEN", "")
    META_GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v21.0")
    # "production": first contact uses approved templates, invites use reply buttons (WHATSAPP_TEMPLATES.md).
    # "dev": greeting and enrolment invite go as simple text, so testing works before templates are approved.
    WHATSAPP_MODE = os.getenv("WHATSAPP_MODE", "production").strip().lower()
    # First contact with a parent must be an approved template (WhatsApp 24-hour rule).
    # Meta test numbers come with "hello_world"; replace it with the school's approved greeting template.
    WHATSAPP_GREETING_TEMPLATE = os.getenv("WHATSAPP_GREETING_TEMPLATE", "hello_world")
    WHATSAPP_GREETING_TEMPLATE_LANG = os.getenv("WHATSAPP_GREETING_TEMPLATE_LANG", "en_US")
    # Enrolment invite (Marketing template, see docs/whatsapp-templates.md) and the sign-up link
    ENROLMENT_INVITE_TEMPLATE = os.getenv("ENROLMENT_INVITE_TEMPLATE", "enrolment_invite")
    ENROLMENT_TEMPLATE_LANG = os.getenv("ENROLMENT_TEMPLATE_LANG", "en")
    ENROLMENT_URL = os.getenv("ENROLMENT_URL", "https://kidzcorner.live/")
    # Only for local experiments. Never enable in production.
    ALLOW_UNSIGNED_WEBHOOKS = _bool("ALLOW_UNSIGNED_WEBHOOKS", False)

    # --- OpenAI (env fallbacks; can also be set in the Platform UI) ----------
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    OPENAI_TRANSCRIBE_MODEL = os.getenv("OPENAI_TRANSCRIBE_MODEL", "whisper-1")

    MAX_VOICE_NOTE_BYTES = int(os.getenv("MAX_VOICE_NOTE_BYTES", str(16 * 1024 * 1024)))
    MAX_CONTENT_LENGTH = MAX_VOICE_NOTE_BYTES + 1024 * 1024


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    ADMIN_API_TOKEN = "test-admin-token"
    ADMIN_SECRET_KEY = ""
    REDIS_URL = ""
    RATELIMIT_ENABLED = False
    KC_TO_ASSISTANT_SECRET = "kc-to-assistant-test-secret"
    ASSISTANT_TO_KC_SECRET = "assistant-to-kc-test-secret"
    ENCRYPTION_KEY = "4X8n3l7cH0m3rQ6lWJ1o3qk8GZb1r2s7a9T0yVwXc1E="
    META_APP_SECRET = "meta-test-secret"
    META_VERIFY_TOKEN = "verify-me"
    OPENAI_API_KEY = ""
