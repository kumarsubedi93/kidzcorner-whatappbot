import logging
import os

from dotenv import load_dotenv
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

from .config import Config  # noqa: E402  (needs env loaded first)
from .extensions import db  # noqa: E402


def create_app(config_object=None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object or Config)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    # Use the psycopg 3 driver for any plain postgres:// or postgresql:// URL.
    uri = app.config["SQLALCHEMY_DATABASE_URI"]
    for prefix in ("postgres://", "postgresql://"):
        if uri.startswith(prefix):
            app.config["SQLALCHEMY_DATABASE_URI"] = "postgresql+psycopg://" + uri[len(prefix):]

    db.init_app(app)

    if app.config.get("TRUSTED_PROXIES"):
        from werkzeug.middleware.proxy_fix import ProxyFix

        n = app.config["TRUSTED_PROXIES"]
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=n, x_proto=n, x_host=n)

    from .extensions import limiter

    app.config.setdefault("RATELIMIT_STORAGE_URI", app.config.get("REDIS_URL") or "memory://")
    app.config["RATELIMIT_HEADERS_ENABLED"] = True
    limiter.init_app(app)

    from .kidzcorner.mock_api import bp as mock_kc_bp
    from .routes.admin_api import bp as admin_bp
    from .routes.kidzcorner_api import bp as kc_api_bp
    from .routes.webhook import bp as webhook_bp

    limiter.limit(lambda: app.config["RATELIMIT_WEBHOOK"])(webhook_bp)
    app.register_blueprint(webhook_bp)
    app.register_blueprint(kc_api_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(mock_kc_bp)

    @app.get("/healthz")
    @limiter.exempt
    def healthz():
        return {"ok": True}

    @app.errorhandler(HTTPException)
    def http_error(exc: HTTPException):
        return jsonify({"error": exc.description or exc.name}), exc.code

    from .cli import register_cli

    register_cli(app)
    _check_config(app)
    return app


def _check_config(app: Flask) -> None:
    log = logging.getLogger("config")
    if app.testing:
        return
    if not (app.config.get("ADMIN_SECRET_KEY") and app.config.get("ADMIN_KEY_ID")):
        log.warning("ADMIN_KEY_ID / ADMIN_SECRET_KEY not set - admin API falls back to the bearer token")
    for key in ("ENCRYPTION_KEY", "KC_TO_ASSISTANT_SECRET", "ASSISTANT_TO_KC_SECRET"):
        if not app.config.get(key):
            log.warning("%s is not set - see backend/.env.example", key)
    if app.config["ALLOW_UNSIGNED_WEBHOOKS"]:
        log.warning("ALLOW_UNSIGNED_WEBHOOKS is ON - never use this in production")
