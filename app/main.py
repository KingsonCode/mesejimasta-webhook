# app/main.py
from __future__ import annotations

import importlib
import os
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.httpsredirect import HTTPSRedirectMiddleware
from starlette.types import ASGIApp

# 🚀 API router ya campaigns (MVP ya /api/messages/send)
from app.api import campaigns as campaigns_api

# Optional ProxyHeaders (older Starlette fallback)
try:
    from starlette.middleware.proxy_headers import ProxyHeadersMiddleware  # type: ignore
except Exception:  # noqa: BLE001
    ProxyHeadersMiddleware = None  # type: ignore[assignment]

from app.core.config import settings
from app.db.session import SessionLocal, db_ping, engine
from app.routes.admin import router as admin_router
from app.routes.campaigns import router as campaigns_router
from app.routes.license import router as license_router
from app.routes.messages import router as messages_router  # ya zamani, tunaiacha
from app.routes.public import router as public_router

app = FastAPI(title="MesejiMasta Webhook")

# ──────────────────────────────────────────────────────────────────────────────
# Proxy/TLS awareness
# ──────────────────────────────────────────────────────────────────────────────
if settings.TRUST_X_FORWARDED and ProxyHeadersMiddleware is not None:
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")  # type: ignore[arg-type]

if settings.FORCE_HTTPS:
    app.add_middleware(HTTPSRedirectMiddleware)

# ──────────────────────────────────────────────────────────────────────────────
# CORS (ENV + local dev origins)
# ──────────────────────────────────────────────────────────────────────────────
dev_origins = ["http://localhost:3030", "http://127.0.0.1:3030"]
env_origins = settings.CORS_ALLOW_ORIGINS or []
allow_origins = list(dict.fromkeys([*env_origins, *dev_origins]))  # dedupe, keep order

allow_methods = settings.CORS_ALLOW_METHODS or ["*"]
allow_headers = settings.CORS_ALLOW_HEADERS or ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=allow_methods if allow_methods != ["*"] else ["*"],
    allow_headers=allow_headers if allow_headers != ["*"] else ["*"],
)


# ──────────────────────────────────────────────────────────────────────────────
# Request body size guard (light-weight; relies on Content-Length)
# ──────────────────────────────────────────────────────────────────────────────
class MaxBodySizeMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, max_body_bytes: int) -> None:
        super().__init__(app)
        self.max_body_bytes = max_body_bytes

    async def dispatch(self, request: Request, call_next):
        cl = request.headers.get("content-length")
        if cl and cl.isdigit() and int(cl) > self.max_body_bytes:
            from fastapi.responses import JSONResponse

            return JSONResponse({"detail": "Request body too large"}, status_code=413)
        return await call_next(request)


app.add_middleware(MaxBodySizeMiddleware, max_body_bytes=settings.MAX_JSON_BODY)


# ──────────────────────────────────────────────────────────────────────────────
# Health + root
# ──────────────────────────────────────────────────────────────────────────────
@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.get("/healthz")
def healthz() -> dict[str, bool]:
    return {"ok": True}


@app.get("/")
def root() -> dict[str, str]:
    return {"service": "MesejiMasta Webhook", "status": "ok"}


# ──────────────────────────────────────────────────────────────────────────────
# Debug endpoints (guarded by MM_DEBUG)
# ──────────────────────────────────────────────────────────────────────────────
class DebugVerifyPayload(BaseModel):
    license_token: str


if settings.MM_DEBUG:

    @app.get("/debug/env")
    def debug_env() -> dict[str, Any]:
        pk = os.getenv("LICENSE_PUBLIC_KEY_B64") or os.getenv("PUBLIC_KEY_B64") or ""
        return {"has_key": bool(pk), "key_len": len(pk)}

    @app.post("/debug/verify")
    def debug_verify(payload: DebugVerifyPayload) -> dict[str, Any]:
        tok = (payload.license_token or "").strip()
        pk = (os.getenv("LICENSE_PUBLIC_KEY_B64") or os.getenv("PUBLIC_KEY_B64") or "").strip()
        if not pk:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Server license key missing",
            )
        from app.services.license import LicenseError, verify_ms_license  # local import to avoid cycles

        try:
            claims = verify_ms_license(tok, pk)
            return {"dots": tok.count("."), "claims": claims}
        except LicenseError:
            return {"dots": tok.count("."), "error": "invalid"}

    @app.get("/debug/db")
    def debug_db() -> dict[str, Any]:
        """Safe DB peek; tolerates missing LicenseDevice model."""
        from sqlalchemy import func

        try:
            try:
                from app.models.license_device import LicenseDevice  # type: ignore
            except Exception:  # noqa: BLE001
                LicenseDevice = None  # type: ignore[assignment]

            count_val = 0
            if LicenseDevice is not None:
                with SessionLocal() as s:
                    count_val = s.query(func.count(LicenseDevice.device_id)).scalar() or 0
            return {"engine_url": str(engine.url), "license_devices_count": int(count_val)}
        except (SQLAlchemyError, OSError):
            return {"engine_url": str(engine.url), "license_devices_count": -1}


# ──────────────────────────────────────────────────────────────────────────────
# Routers
# ──────────────────────────────────────────────────────────────────────────────
app.include_router(public_router)
app.include_router(license_router)  # /api/license/...
app.include_router(campaigns_router)  # routes za zamani za campaigns
app.include_router(messages_router)  # routes nyingine za messages (kama zipo)

# 🚀 NEW: MVP endpoint ya /api/messages/send kutoka app.api.campaigns
app.include_router(campaigns_api.router)

app.include_router(admin_router)  # /api/admin/metrics (+ plan filter)

# ──────────────────────────────────────────────────────────────────────────────
# Optional: DB bootstrap for quick dev (DISABLE in prod)
# ──────────────────────────────────────────────────────────────────────────────
if settings.MM_BOOTSTRAP_DB:
    try:
        for mod in (
            "app.models.license",
            "app.models.license_device",
            "app.models.trial",
            "app.models.user",
        ):
            importlib.import_module(mod)
        from app.db.base import Base

        Base.metadata.create_all(bind=engine)
    except (ModuleNotFoundError, AttributeError, SQLAlchemyError):
        # Silent in dev bootstrap mode
        pass


# ──────────────────────────────────────────────────────────────────────────────
# Startup DB ping (skippable via env)
# ──────────────────────────────────────────────────────────────────────────────
@app.on_event("startup")
def _startup_check() -> None:
    # Skip DB ping in dev if env flag set
    if os.getenv("MM_SKIP_DB_PING") == "1":
        return
    if not db_ping():
        raise RuntimeError("Database healthcheck failed (db_ping==False)")
