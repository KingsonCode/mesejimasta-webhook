from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def _engine_kwargs(url_str: str) -> dict:
    """
    Build engine kwargs safely per dialect.
    Avoid passing Postgres-only pool options to other dialects.
    """
    url = make_url(url_str)
    kw: dict = {
        "pool_pre_ping": settings.DB_POOL_PRE_PING,
        # future=True is redundant on SQLAlchemy 2.x, but harmless; omit if you prefer.
        # "future": True,
    }

    if url.drivername.startswith("postgres"):
        # QueuePool settings apply to PG
        kw["pool_size"] = settings.DB_POOL_SIZE
        kw["max_overflow"] = settings.DB_MAX_OVERFLOW
        kw["pool_recycle"] = settings.DB_POOL_RECYCLE
    elif url.drivername.startswith("sqlite"):
        # FastAPI multi-thread use
        kw["connect_args"] = {"check_same_thread": False}
        # Optional: for file-based SQLite, the default pool is fine.
        # For in-memory SQLite across threads, consider StaticPool.
        # from sqlalchemy.pool import StaticPool
        # kw["poolclass"] = StaticPool
    # else: leave as defaults for other dialects

    return kw


# Create engine once
_ENGINE = create_engine(settings.DATABASE_URL, **_engine_kwargs(settings.DATABASE_URL))

# Session factory
SessionLocal = sessionmaker(
    bind=_ENGINE,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=Session,  # type: ignore[arg-type]
)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency: yields a DB session and guarantees close().
    Usage: def endpoint(db: Session = Depends(get_db)): ...
    """
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()
