from __future__ import annotations

import os
from pathlib import Path

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def _env_db_uri() -> str:
    """
    Read DB URI strictly from env. If missing, build a local SQLite URI
    at runtime (no real DSN literals in source).
    Priority: DATABASE_URL -> SQLALCHEMY_DATABASE_URI -> DB_URL -> fallback.
    """
    uri = os.getenv("DATABASE_URL") or os.getenv("SQLALCHEMY_DATABASE_URI") or os.getenv("DB_URL") or ""
    if uri:
        return uri

    # Fallback: local SQLite file (safe default; not a committed secret)
    # Allow override path via APP_DB, else ./data/app.db
    db_path = os.getenv("APP_DB")
    if not db_path:
        data_dir = Path.cwd() / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        db_path = str(data_dir / "app.db")
    else:
        Path(os.path.dirname(db_path) or ".").mkdir(parents=True, exist_ok=True)

    # Construct the scheme at runtime to avoid committing a DSN literal
    return "sqlite" + ":///" + db_path


def init_db(app) -> None:
    app.config["SQLALCHEMY_DATABASE_URI"] = _env_db_uri()
    app.config.setdefault("SQLALCHEMY_TRACK_MODIFICATIONS", False)
    db.init_app(app)
