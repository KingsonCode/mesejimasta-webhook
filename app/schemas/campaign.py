# mesejimasta_site/webhook/app/schemas/campaign.py
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.enums import CampaignStatus

# ---------------------------------------------------------------------------
# 1) SEND PAYLOAD (Desktop/Electron/Web → API)
# ---------------------------------------------------------------------------


class SendPayload(BaseModel):
    """
    Payload received from clients initiating a send operation.
    """

    audience: list[str] = Field(default_factory=list)
    message: str = Field(..., min_length=1)
    branding_opt_in: bool = False


class SendResponse(BaseModel):
    """
    Response sent back after a send attempt.
    """

    accepted: int
    failed: int
    plan: str
    brandingApplied: bool


# ---------------------------------------------------------------------------
# 2) CAMPAIGN CREATE + BULK RECIPIENTS
# ---------------------------------------------------------------------------


class CampaignCreate(BaseModel):
    """
    Payload ya kuunda campaign mpya.
    message_body na sender_profile_id zinaweza kuja baadaye (optional).
    """

    name: str
    message_body: str | None = None
    sender_profile_id: UUID | None = None


class BulkRecipientsCreate(BaseModel):
    """
    Payload ya kupokea list ya recipients kwa campaign.
    """

    raw_phones: list[str]


# ---------------------------------------------------------------------------
# 3) CAMPAIGN SUMMARY (DB Models → API Response)
# ---------------------------------------------------------------------------


class CampaignSummary(BaseModel):
    """
    Lightweight summary of a campaign, suitable for listings or dashboards.
    """

    id: UUID
    tenant_id: UUID
    sender_profile_id: UUID

    name: str
    status: CampaignStatus

    total_recipients: int
    valid_recipients: int
    invalid_recipients: int
    pending_recipients: int

    created_at: datetime
    updated_at: datetime | None = None

    class Config:
        orm_mode = True


# ---------------------------------------------------------------------------
# 4) OPTIONAL FUTURE API SCHEMA (Expandable)
# ---------------------------------------------------------------------------
# Example placeholder if later you want a detailed view:
#
# class CampaignDetail(CampaignSummary):
#     recipients: list[RecipientSchema]
#
#     class Config:
#         orm_mode = True
