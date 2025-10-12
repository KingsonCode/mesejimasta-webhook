from __future__ import annotations

import os
from logging.config import fileConfig
from typing import Any, cast
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from alembic import context
from sqlalchemy import engine_from_config, pool

# --- Alembic config & logging
config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# --- Read & normalize DATABASE_URL (no DSN literals hard-coded)
db_url = os.getenv("DATABASE_URL")
if not db_url:
    raise RuntimeError("DATABASE_URL environment variable is not set")

u = urlsplit(db_url)  # scheme, netloc, path, query, fragment
scheme = u.scheme
netloc = u.netloc
path = u.path
query = dict(parse_qsl(u.query, keep_blank_values=True))

# Normalize driver: postgres / postgresql -> postgresql+psycopg
if scheme in ("postgres", "postgresql"):
    scheme = "postgresql+psycopg"

# Enforce SSL unless caller already set it
query.setdefault("sslmode", "require")

db_url_norm = urlunsplit((scheme, netloc, path, urlencode(query, doseq=True), u.fragment))

# Plumb the URL into Alembic config
config.set_main_option("sqlalchemy.url", db_url_norm)

# --- Use the shared Base (one metadata for whole project)
# Ensure all models attach to this Base's metadata
import mesejimasta_site.webhook.models  # noqa: F401,E402
import server.models  # noqa: F401,E402
from core.db import Base  # noqa: E402

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    context.configure(
        url=db_url_norm,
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
