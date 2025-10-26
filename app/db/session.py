# app/db/session.py
from __future__ import annotations

from collections.abc import Generator, Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def _resolved_url() -> str:
    """
    Resolve DB URL. Fallback to local SQLite for dev if not provided.
    """
    if settings.DATABASE_URL and settings.DATABASE_URL.strip():
        return settings.DATABASE_URL.strip()
    # Dev-friendly fallback (file-based; safer than in-memory for multi-thread servers)
    return "sqlite:///./dev.db"


def _engine_kwargs(url_str: str) -> dict[str, Any]:
    """
    Build engine kwargs safely per dialect.
    Avoid passing Postgres-only pool options to other dialects.
    """
    url = make_url(url_str)  # no need to import URL
    kw: dict[str, Any] = {
        "pool_pre_ping": settings.DB_POOL_PRE_PING,
        "future": True,
    }

    if url.drivername.startswith("postgres"):
        kw["pool_size"] = settings.DB_POOL_SIZE
        kw["max_overflow"] = settings.DB_MAX_OVERFLOW
        kw["pool_recycle"] = settings.DB_POOL_RECYCLE
    elif url.drivername.startswith("sqlite"):
        # For FastAPI multi-threaded servers
        kw["connect_args"] = {"check_same_thread": False}
        # If you ever use in-memory SQLite across threads, consider StaticPool.
        # from sqlalchemy.pool import StaticPool
        # kw["poolclass"] = StaticPool
    return kw


# ----- Engine (exported) -----
DATABASE_URL = _resolved_url()
engine = create_engine(DATABASE_URL, **_engine_kwargs(DATABASE_URL))

# ----- Session factory -----
SessionLocal: sessionmaker[Session] = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=Session,  # type: ignore[arg-type]
)


# ----- FastAPI dependency -----
def get_db() -> Generator[Session, None, None]:
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ----- Healthcheck -----
def db_ping() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except (SQLAlchemyError, OSError):
        return False


# ----- Transactional context -----
@contextmanager
def transactional_session() -> Iterator[Session]:
    db: Session = SessionLocal()
    try:
        with db.begin():
            yield db
    finally:
        db.close()
