"""Platform-level settings (OpenAI + Meta app credentials).

Values saved in the test UI (DB, encrypted) win over environment variables.
"""
from typing import Any, Dict

from flask import current_app

from .extensions import db
from .models import PlatformSettings
from .security import decrypt


def _row() -> PlatformSettings:
    row = db.session.get(PlatformSettings, 1)
    if row is None:
        row = PlatformSettings(id=1)
        db.session.add(row)
        db.session.commit()
    return row


def get_platform_row() -> PlatformSettings:
    return _row()


def get_platform_settings() -> Dict[str, Any]:
    cfg = current_app.config
    row = _row()
    return {
        "openai_api_key": decrypt(row.openai_api_key_enc) or cfg["OPENAI_API_KEY"],
        "openai_model": row.openai_model or cfg["OPENAI_MODEL"],
        "openai_transcribe_model": row.openai_transcribe_model or cfg["OPENAI_TRANSCRIBE_MODEL"],
        "meta_app_secret": decrypt(row.meta_app_secret_enc) or cfg["META_APP_SECRET"],
        "meta_verify_token": row.meta_verify_token or cfg["META_VERIFY_TOKEN"],
        "meta_graph_version": row.meta_graph_version or cfg["META_GRAPH_VERSION"],
    }
