# webhook/alembic/env.py
from __future__ import annotations

import os
import sys
from configparser import ConfigParser
from logging.config import fileConfig
from pathlib import Path
from typing import Any, cast

from alembic import context
from sqlalchemy import engine_from_config, pool

# ---------- Make 'webhook/' importable regardless of CWD ----------
WEBHOOK_DIR = Path(__file__).resolve().parents[1]  # .../webhook
if str(WEBHOOK_DIR) not in sys.path:
    sys.path.insert(0, str(WEBHOOK_DIR))
# ------------------------------------------------------------------

config = context.config
config_file = config.config_file_name

# Optional logging: only if the sections exist (allows minimal alembic.ini)
if config_file:
    cp = ConfigParser()
    cp.read(config_file)
    if cp.has_section("loggers") and cp.has_section("handlers") and cp.has_section("formatters"):
        fileConfig(config_file)


def normalize_db_url(url: str) -> str:
    """Normalize to SQLAlchemy + psycopg3 and ensure sslmode=require."""
    if not url:
        return url
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://") and "+psycopg" not in url:
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    if "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


# Read DB URL from env and inject into Alembic config
DB_URL = normalize_db_url(os.getenv("DATABASE_URL", ""))  # REQUIRED
if not DB_URL:
    raise RuntimeError("DATABASE_URL is not set")
config.set_main_option("sqlalchemy.url", DB_URL)

# Import metadata AFTER sys.path and sqlalchemy.url are set
from models import Base  # noqa: E402

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    section: dict[str, Any] = cast(dict[str, Any], config.get_section(config.config_ini_section) or {})
    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        future=True,  # SQLAlchemy 2.x compatible
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
