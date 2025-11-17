from __future__ import annotations

from collections.abc import Generator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

# ============================================================
# DB ENGINE + SESSION (kama ulivyokuwa nayo kabla)
# ============================================================


def _engine_kwargs(url_str: str) -> dict:
    """
    Build engine kwargs safely per dialect.
    Avoid passing Postgres-only pool options to other dialects.
    """
    url = make_url(url_str)
    kw: dict = {
        "pool_pre_ping": settings.DB_POOL_PRE_PING,
    }

    if url.drivername.startswith("postgres"):
        # QueuePool settings apply to PG
        kw["pool_size"] = settings.DB_POOL_SIZE
        kw["max_overflow"] = settings.DB_MAX_OVERFLOW
        kw["pool_recycle"] = settings.DB_POOL_RECYCLE
    elif url.drivername.startswith("sqlite"):
        # FastAPI multi-thread use
        kw["connect_args"] = {"check_same_thread": False}

    return kw


# Create engine once
_ENGINE = create_engine(
    settings.DATABASE_URL,
    **_engine_kwargs(settings.DATABASE_URL),
)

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


# ============================================================
# ROUTER: /api/messages/send  (MVP kwa desktop campaigns)
# ============================================================

router = APIRouter(prefix="/api", tags=["campaigns"])


class MessageSendPayload(BaseModel):
    phone: str
    message: str
    device_id: str | None = None
    platform: str | None = None


@router.post("/messages/send")
async def send_single_message(
    payload: MessageSendPayload,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """
    MVP endpoint ya kutuma meseji moja.

    TODO: Hapa baadaye utaunganisha na WhatsApp sender wako halisi
    (kuandika DB, ku-push kwenye simu, n.k.)
    """

    # Log ndogo tu kwa sasa (usipate panic kama logger haipo advanced)
    try:
        request.app.logger.info(  # type: ignore[attr-defined]
            "MVP /api/messages/send called",
            extra={
                "phone": payload.phone,
                "device_id": payload.device_id,
                "platform": payload.platform,
            },
        )
    except Exception:  # noqa: BLE001
        # Kama logger haipatikani hatutaki kuvunja request
        pass

    # For now rudisha response safi inayotarajiwa na desktop app
    return {
        "ok": True,
        "status": "queued",
        "phone": payload.phone,
        "device_id": payload.device_id,
        "platform": payload.platform,
    }
