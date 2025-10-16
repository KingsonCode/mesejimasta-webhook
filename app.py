# mesejimasta_site/webhook/app.py
from __future__ import annotations

import os
from pathlib import Path

from flask import Blueprint, Flask
from sqlalchemy.engine import URL

from .db import db


def _import_campaigns_bp() -> Blueprint:
    """Import the campaigns blueprint using a tolerant resolution order."""
    try:
        from mesejimasta_site.webhook.routes.campaigns import bp as campaigns_bp  # type: ignore

        return campaigns_bp
    except ImportError:
        try:
            from .routes.campaigns import bp as campaigns_bp  # type: ignore

            return campaigns_bp
        except ImportError:
            from routes.campaigns import bp as campaigns_bp  # type: ignore

            return campaigns_bp


def _sqlite_fallback_url() -> str:
    """
    Build a local SQLite URL at runtime, without embedding any DSN-like literal.
    Uses APP_DB if set; else ./data/app.db.
    """
    db_path = os.getenv("APP_DB")
    if not db_path:
        data_dir = Path.cwd() / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        db_path = str(data_dir / "app.db")
    else:
        Path(os.path.dirname(db_path) or ".").mkdir(parents=True, exist_ok=True)

    # Use SQLAlchemy's URL helper to avoid DSN literals in source
    return str(URL.create(drivername="sqlite", database=db_path))


def _resolve_db_uri() -> str:
    """
    Read DB URI strictly from env; fallback to runtime SQLite URL if absent.
    Priority: DATABASE_URL -> SQLALCHEMY_DATABASE_URI -> DB_URL -> fallback.
    """
    env_uri = os.getenv("DATABASE_URL") or os.getenv("SQLALCHEMY_DATABASE_URI") or os.getenv("DB_URL") or ""
    return env_uri if env_uri else _sqlite_fallback_url()


def create_app() -> Flask:
    app = Flask(__name__)

    # Database: strictly env-driven with a runtime-built SQLite fallback.
    app.config["SQLALCHEMY_DATABASE_URI"] = _resolve_db_uri()
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)

    # Blueprints
    campaigns_bp = _import_campaigns_bp()
    app.register_blueprint(campaigns_bp, url_prefix="/api/campaigns")

    # Health endpoints
    @app.get("/healthz")
    def healthz():
        return {"ok": True, "service": "MesejiMasta"}, 200

    @app.get("/")
    def root():
        return {"ok": True, "msg": "MesejiMasta API"}, 200

    return app


# WSGI entrypoint for servers that import `app`
app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")), debug=True)
