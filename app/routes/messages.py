# app/routes/messages.py
from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

router = APIRouter(
    prefix="/api/messages",
    tags=["messages"],
)


class SendMessageBody(BaseModel):
    phone: str
    message: str
    device_id: str | None = None
    platform: str | None = None


class WhatsAppSendError(Exception):
    """Error kutoka kwa WhatsApp Cloud API."""


async def send_via_whatsapp_cloud(phone: str, message: str) -> dict[str, Any]:
    """
    Tuma ujumbe mmoja kupitia WhatsApp Cloud API.

    Inategemea env vars (moja wapo ya kila pair):
      - token:
          WHATSAPP_CLOUD_TOKEN au WHATSAPP_TOKEN
      - phone_id:
          WHATSAPP_PHONE_NUMBER_ID au WHATSAPP_PHONE_ID au WA_PHONE_ID
      - WHATSAPP_API_VERSION (optional, default 'v17.0')
    """
    token = os.getenv("WHATSAPP_CLOUD_TOKEN") or os.getenv("WHATSAPP_TOKEN") or ""
    phone_number_id = (
        os.getenv("WHATSAPP_PHONE_NUMBER_ID")
        or os.getenv("WHATSAPP_PHONE_ID")  # 👈 hili ndilo ulilonalo kwenye .env
        or os.getenv("WA_PHONE_ID")
        or ""
    )

    if not token or not phone_number_id:
        raise WhatsAppSendError(
            "WhatsApp Cloud API env vars missing "
            "(WHATSAPP_CLOUD_TOKEN/WHATSAPP_TOKEN + "
            "WHATSAPP_PHONE_NUMBER_ID/WHATSAPP_PHONE_ID/WA_PHONE_ID)."
        )

    # Normalize phone: toa spaces, acha nambari tu; WA Cloud mara nyingi hupokea bila "+"
    to = phone.strip().replace(" ", "")
    if to.startswith("+"):
        to = to[1:]

    version = os.getenv("WHATSAPP_API_VERSION", "v17.0")
    url = f"https://graph.facebook.com/{version}/{phone_number_id}/messages"

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {
            "preview_url": False,
            "body": message,
        },
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(url, headers=headers, json=payload)

    data = resp.json()

    if resp.status_code >= 400:
        detail = data.get("error", {}).get("message") or data.get("error", {}).get("error_user_msg") or str(data)
        raise WhatsAppSendError(f"Cloud API HTTP {resp.status_code}: {detail}")

    return data


@router.post("/send")
async def send_message(body: SendMessageBody) -> dict[str, Any]:
    """
    Endpoint inayotumiwa na:
      - Electron main.ts → /api/messages/send
      - Client-web (CampaignForm) → Electron bridge
    """
    try:
        data = await send_via_whatsapp_cloud(body.phone, body.message)
    except WhatsAppSendError as err:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(err),
        ) from err
    except httpx.HTTPError as err:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"WhatsApp HTTP error: {err}",
        ) from err

    # Jaribu kuchota message_id kutoka kwa response ya WhatsApp
    message_id: str | None = None
    messages = data.get("messages")
    if isinstance(messages, list) and messages:
        msg0 = messages[0]
        if isinstance(msg0, dict):
            message_id = msg0.get("id")

    return {
        "ok": True,
        "status": "ok",
        "provider": "whatsapp_cloud",
        "phone": body.phone,
        "message_id": message_id,
        "raw": data,
    }
