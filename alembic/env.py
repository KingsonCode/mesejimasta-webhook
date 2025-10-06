from __future__ import annotations

import os
import sys
from configparser import ConfigParser
from logging.config import fileConfig
from pathlib import Path
from typing import Any, cast

from alembic import context
from sqlalchemy import engine_from_config, pool

# ---------- Make sure 'webhook/' is importable regardless of CWD ----------
# env.py location: .../webhook/alembic/env.py  → parent(1) = .../webhook
WEBHOOK_DIR = Path(__file__).resolve().parents[1]
if str(WEBHOOK_DIR) not in sys.path:
    sys.path.insert(0, str(WEBHOOK_DIR))
# -------------------------------------------------------------------------

config = context.config
config_file = config.config_file_name

# Load logging config ONLY if sections exist (so we can keep a minimal alembic.ini)
if config_file:
    cp = ConfigParser()
    cp.read(config_file)
    if cp.has_section("loggers") and cp.has_section("handlers") and cp.has_section("formatters"):
        fileConfig(config_file)

# Override URL from env if present
DB_URL = os.getenv("DATABASE_URL")
if DB_URL:
    config.set_main_option("sqlalchemy.url", DB_URL)

# Import metadata AFTER path and URL set
from models import Base  # noqa: E402

target_metadata = Base.metadata


def run_migrations_offline():
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    section: dict[str, Any] = cast(dict[str, Any], config.get_section(config.config_ini_section) or {})
    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
