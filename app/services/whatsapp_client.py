# mesejimasta_site/webhook/app/services/whatsapp_client.py
from __future__ import annotations

import logging
from collections.abc import Sequence

import httpx

from app.models.sender_profile import SenderProfile

logger = logging.getLogger(__name__)


class WhatsAppClient:
    """
    Thin client for WhatsApp Cloud API bound to a specific SenderProfile.
    Bullet-proof enough to handle network errors and partial failures.
    """

    GRAPH_BASE_URL = "https://graph.facebook.com/v20.0"

    def __init__(self, sender_profile: SenderProfile):
        # Avoid using SQLAlchemy Column objects directly in conditionals.
        phone_number_id = getattr(sender_profile, "phone_number_id", None)
        access_token = getattr(sender_profile, "access_token", None)

        if not phone_number_id:
            raise ValueError("SenderProfile is missing phone_number_id")
        if not access_token:
            raise ValueError("SenderProfile is missing access_token")

        self.sender_profile = sender_profile
        self.phone_number_id: str = str(phone_number_id)
        self.access_token: str = str(access_token)

    async def check_contacts(self, phones: Sequence[str]) -> dict[str, bool]:
        """
        Returns dict: { "+2557xxxx": True/False } where True = WhatsApp user.
        Uses batching and error handling.
        """
        # Meta allows multiple contacts, but to be safe we cap batch size.
        max_batch_size = 50
        result: dict[str, bool] = {}

        async with httpx.AsyncClient(timeout=10.0) as client:
            for i in range(0, len(phones), max_batch_size):
                batch = list(phones[i : i + max_batch_size])
                if not batch:
                    continue

                # Use tuple of tuples to satisfy httpx QueryParamTypes typing.
                params: tuple[tuple[str, str], ...] = tuple(("contacts", p) for p in batch)
                url = f"{self.GRAPH_BASE_URL}/{self.phone_number_id}/contacts"
                headers = {
                    "Authorization": f"Bearer {self.access_token}",
                }

                try:
                    resp = await client.post(url, params=params, headers=headers)
                except httpx.RequestError as exc:
                    logger.error(
                        "WhatsApp /contacts network error for sender %s: %s",
                        self.sender_profile.id,
                        exc,
                    )
                    # Mark all in this batch as False (unknown) – we can re-try later if needed
                    for p in batch:
                        result.setdefault(p, False)
                    continue

                if resp.status_code != 200:
                    logger.error(
                        "WhatsApp /contacts HTTP %s for sender %s: %s",
                        resp.status_code,
                        self.sender_profile.id,
                        resp.text,
                    )
                    for p in batch:
                        result.setdefault(p, False)
                    continue

                data = resp.json()
                contacts = data.get("contacts", []) or []

                # Initialize defaults as False
                for p in batch:
                    result.setdefault(p, False)

                for item in contacts:
                    input_number = item.get("input")
                    wa_id = item.get("wa_id")
                    if input_number is None:
                        continue
                    if wa_id:
                        result[input_number] = True

        return result
