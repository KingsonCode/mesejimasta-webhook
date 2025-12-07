# app/api/routes/messages.py
from __future__ import annotations

import logging
import os
from collections.abc import Generator
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Body, Depends, Request
from sqlalchemy.orm import Session

from app.db.session import SessionLocal

logger = logging.getLogger(__name__)

print("MM_DEBUG USING MESSAGES ROUTER FROM:", __file__)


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


router = APIRouter(prefix="/api/messages", tags=["messages"])


@router.post("/send")
async def send_message(
    payload: Annotated[dict[str, Any], Body(...)],
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """
    MVP: /api/messages/send

    - Pokea raw JSON kutoka desktop / client-web
    - Log payload
    - Tuma normal text kwenda WhatsApp Cloud API (kwa sasa kwa namba ya kwanza tu)
    """

    # ----------------------------
    # 1) Chota fields muhimu
    # ----------------------------
    message = str(payload.get("message") or payload.get("text") or payload.get("body") or "").strip()

    phone_raw: Any = payload.get("phone") or payload.get("to")

    if not phone_raw:
        raw_numbers = (
            payload.get("numbers") or payload.get("targets") or payload.get("phones") or payload.get("recipients")
        )
        if isinstance(raw_numbers, list) and raw_numbers:
            phone_raw = raw_numbers[0]

    phone_raw = str(phone_raw or "").strip()

    if not phone_raw or not message:
        return {
            "ok": False,
            "status": "phone_or_message_missing",
            "reason": "phone_or_message_missing",
            "payload_keys": list(payload.keys()),
        }

    phone = phone_raw.replace("+", "").strip()
    device_id = (payload.get("device_id") or payload.get("deviceId") or "UNKNOWN").strip()
    platform = (payload.get("platform") or payload.get("platform_id") or "client-web").strip()
    campaign_id = payload.get("campaign_id") or payload.get("campaignId")

    # ----------------------------
    # 2) WhatsApp Cloud config (env-based, simplified)
    # ----------------------------
    phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID") or os.getenv("PHONE_NUMBER_ID")

    token = os.getenv("WHATSAPP_CLOUD_TOKEN") or os.getenv("WHATSAPP_TOKEN") or os.getenv("WHATSAPP_CLOUD_ACCESS_TOKEN")

    graph_version = os.getenv("WHATSAPP_API_VERSION") or "v20.0"

    print("MM_WHATSAPP_DEBUG graph_version:", graph_version)

    try:
        logger.info(
            "WHATSAPP_ENV phone_number_id=%s token_prefix=%s graph_version=%s",
            phone_number_id,
            (token or "")[:10],
            graph_version,
        )
    except Exception:  # noqa: BLE001
        pass

    if not phone_number_id or not token:
        return {
            "ok": False,
            "status": "no_provider_config",
            "reason": "missing_whatsapp_env",
        }

    url = f"https://graph.facebook.com/{graph_version}/{phone_number_id}/messages"

    # ----------------------------
    # 3) Call WhatsApp Cloud API
    # ----------------------------
    wa_payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "text",
        "text": {"body": message},
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            wa_res = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                json=wa_payload,
            )
    except httpx.RequestError as exc:
        try:
            request.app.logger.error(  # type: ignore[attr-defined]
                "WhatsApp Cloud request error",
                extra={"error": str(exc), "phone": phone, "payload": wa_payload},
            )
        except Exception:  # noqa: BLE001
            pass

        return {
            "ok": False,
            "status": "provider_error",
            "reason": "network_error",
        }

    # ----------------------------
    # 4) Interpret response
    # ----------------------------
    try:
        wa_json = wa_res.json()
    except ValueError:
        wa_json = None

    success = 200 <= wa_res.status_code < 300

    try:
        request.app.logger.info(  # type: ignore[attr-defined]
            "WhatsApp Cloud response",
            extra={
                "status_code": wa_res.status_code,
                "success": success,
                "body": wa_json,
                "phone": phone,
                "campaign_id": campaign_id,
                "device_id": device_id,
                "platform": platform,
            },
        )
    except Exception:  # noqa: BLE001
        pass

    return {
        "ok": success,
        "status": "sent" if success else "provider_rejected",
        "provider": "whatsapp_cloud",
        "phone": phone_raw,
        "message": message,
        "device_id": device_id,
        "platform": platform,
        "campaign_id": campaign_id,
        "provider_status_code": wa_res.status_code,
        "provider_response": wa_json,
    }
