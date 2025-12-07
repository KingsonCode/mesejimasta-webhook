# mesejimasta_site/webhook/app/services/validation_service.py
from __future__ import annotations

import logging
import re

from sqlalchemy.orm import Session

from app.core.enums import CampaignStatus, ValidationStatus
from app.models.campaign import Campaign
from app.models.campaign_recipient import CampaignRecipient
from app.models.sender_profile import SenderProfile
from app.services.whatsapp_client import WhatsAppClient

logger = logging.getLogger(__name__)


class ValidationService:
    """
    Campaign recipients validation:
    - Normalize phone numbers
    - Check WhatsApp registration via /contacts
    - Update CampaignRecipient rows and campaign status
    """

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def normalize_phone(raw: str) -> str | None:
        """
        TZ-focused normalization:
        - Remove non-digits/+.
        - Support:
          * +255XXXXXXXXX
          * 0XXXXXXXXX         -> +255XXXXXXXXX
          * 9-digit starting with 6/7 -> +255XXXXXXXXX  (e.g. 763778251)
          * 255XXXXXXXXX       -> +255XXXXXXXXX
        """
        if not raw:
            return None

        # toa chars zote zisizo namba au +
        s = re.sub(r"[^0-9+]", "", raw)

        # Already in +255XXXXXXXXX
        if s.startswith("+255") and len(s) == 13:
            return s

        # Local 0XXXXXXXXX (e.g. 0763..., 0652..., 0789...)
        if s.startswith("0") and len(s) == 10:
            return "+255" + s[1:]

        # Bare 9-digit mobile (e.g. 763778251, 652505000, 789878000)
        if len(s) == 9 and s[0] in {"6", "7"}:
            return "+255" + s

        # 255XXXXXXXXX without '+' prefix
        if s.startswith("255") and len(s) == 12:
            return "+" + s

        # Otherwise invalid for now
        return None

    async def validate_campaign_recipients(self, campaign_id: str) -> None:
        """
        Main entry:
        - Load campaign + sender_profile
        - Normalize recipients with PENDING status
        - Call WhatsApp /contacts
        - Update rows
        - Update campaign status
        """
        campaign: Campaign | None = self.db.query(Campaign).filter(Campaign.id == campaign_id).one_or_none()
        if not campaign:
            raise ValueError(f"Campaign {campaign_id} not found")

        sender_profile: SenderProfile = campaign.sender_profile

        # Avoid Column[bool] truthiness confusion for type checker
        is_active = bool(getattr(sender_profile, "is_active", False))
        if not is_active:
            raise ValueError("SenderProfile is not active")

        # Mark campaign as VALIDATING
        campaign.status = CampaignStatus.VALIDATING  # type: ignore[assignment]
        self.db.add(campaign)
        self.db.commit()

        # 1) Normalize + collect PENDING recipients
        pending_recipients: list[CampaignRecipient] = (
            self.db.query(CampaignRecipient)
            .filter(
                CampaignRecipient.campaign_id == campaign.id,
                CampaignRecipient.validation_status == ValidationStatus.PENDING,
            )
            .all()
        )

        if not pending_recipients:
            logger.info("No pending recipients for campaign %s", campaign.id)
            campaign.status = CampaignStatus.READY_TO_SEND  # type: ignore[assignment]
            self.db.add(campaign)
            self.db.commit()
            return

        # Normalize
        numbers_to_check: list[str] = []
        recipient_by_number: dict[str, list[CampaignRecipient]] = {}

        for r in pending_recipients:
            # Avoid passing Column[str] to normalize_phone
            raw_phone = str(getattr(r, "raw_phone", "") or "")
            normalized = self.normalize_phone(raw_phone)
            if not normalized:
                r.validation_status = ValidationStatus.INVALID  # type: ignore[assignment]
                r.validation_error_code = "invalid_format"  # type: ignore[assignment]
                r.is_whatsapp_user = None  # type: ignore[assignment]
                self.db.add(r)
                continue

            r.normalized_phone = normalized  # type: ignore[assignment]
            self.db.add(r)

            numbers_to_check.append(normalized)
            recipient_by_number.setdefault(normalized, []).append(r)

        self.db.commit()

        # Remove duplicates before calling WhatsApp
        unique_numbers = sorted(set(numbers_to_check))

        # 2) Call WhatsApp /contacts using WhatsAppClient
        client = WhatsAppClient(sender_profile)
        wa_map = await client.check_contacts(unique_numbers)

        # 3) Update rows based on WhatsApp result
        for phone, is_whatsapp in wa_map.items():
            recipients = recipient_by_number.get(phone, [])
            for r in recipients:
                if is_whatsapp:
                    r.validation_status = ValidationStatus.VALID  # type: ignore[assignment]
                    r.validation_error_code = None  # type: ignore[assignment]
                    r.is_whatsapp_user = True  # type: ignore[assignment]
                else:
                    r.validation_status = ValidationStatus.INVALID  # type: ignore[assignment]
                    r.validation_error_code = "not_whatsapp_user"  # type: ignore[assignment]
                    r.is_whatsapp_user = False  # type: ignore[assignment]
                self.db.add(r)

        self.db.commit()

        # 4) Finally update campaign status
        valid_count = (
            self.db.query(CampaignRecipient)
            .filter(
                CampaignRecipient.campaign_id == campaign.id,
                CampaignRecipient.validation_status == ValidationStatus.VALID,
            )
            .count()
        )
        if valid_count > 0:
            campaign.status = CampaignStatus.READY_TO_SEND  # type: ignore[assignment]
        else:
            # No valid numbers – stay in DRAFT-like state
            campaign.status = CampaignStatus.DRAFT  # type: ignore[assignment]

        self.db.add(campaign)
        self.db.commit()
