# mesejimasta_site/webhook/app/api/routes/campaigns.py
from __future__ import annotations

from collections.abc import Generator

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.enums import CampaignStatus, ValidationStatus
from app.db.session import SessionLocal
from app.models.campaign import Campaign
from app.models.campaign_recipient import CampaignRecipient
from app.models.sender_profile import SenderProfile
from app.models.tenant import Tenant
from app.schemas.campaign import (
    BulkRecipientsCreate,
    CampaignCreate,
    CampaignSummary,
)
from app.services.sender_seed import get_or_create_default_sender
from app.services.validation_service import ValidationService

router = APIRouter(prefix="/api/campaigns", tags=["campaigns"])


def get_db() -> Generator[Session, None, None]:
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_tenant(db: Session) -> Tenant:
    """
    Dev-friendly helper: hakikisha tunapata tenant kila mara.

    - Kama hakuna tenant kabisa, tunatengeneza 'Default Tenant' on the fly.
    - Baadaye utaunganisha hii na auth/session ya mteja kwa multi-tenant mode.
    """
    tenant: Tenant | None = db.query(Tenant).first()
    if tenant is None:
        tenant = Tenant(name="Default Tenant")
        db.add(tenant)
        db.commit()
        db.refresh(tenant)
    return tenant


def _get_campaign_by_id(db: Session, campaign_id: str) -> Campaign | None:
    """
    Compat helper: support both dashed and non-dashed IDs.

    - Kwanza tunajaribu kama ilivyo (campaign_id).
    - Kama haipatikani na ina dashes (UUID string), tunajaribu tena kwa kuondoa dashes.
    """
    campaign: Campaign | None = db.query(Campaign).filter(Campaign.id == campaign_id).one_or_none()

    if campaign is None and "-" in campaign_id:
        alt_id = campaign_id.replace("-", "")
        campaign = db.query(Campaign).filter(Campaign.id == alt_id).one_or_none()

    return campaign


# ---------------------------------------------------------------------------
# POST /api/campaigns - create campaign
# ---------------------------------------------------------------------------


@router.post("", response_model=CampaignSummary, status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: CampaignCreate,
    db: Session = Depends(get_db),  # noqa: B008 - FastAPI dependency injection pattern
):
    tenant = get_current_tenant(db)

    # Chagua SenderProfile:
    if payload.sender_profile_id:
        sender_profile: SenderProfile | None = (
            db.query(SenderProfile)
            .filter(
                SenderProfile.id == payload.sender_profile_id,
                SenderProfile.is_active.is_(True),
            )
            .one_or_none()
        )
        # Kama ID aliyotumwa si valid, rudi kwenye default sender
        if sender_profile is None:
            sender_profile = get_or_create_default_sender(db, tenant)
    else:
        # Hakuna sender_profile_id kwenye payload -> tumia / tengeneza default sender
        sender_profile = get_or_create_default_sender(db, tenant)

    if not sender_profile:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No active sender profile available for this tenant.",
        )

    campaign = Campaign(
        tenant_id=tenant.id,
        sender_profile_id=sender_profile.id,
        name=payload.name,
        message_template_name=None,
        message_body=payload.message_body,
        status=CampaignStatus.DRAFT,
    )

    db.add(campaign)
    db.commit()
    db.refresh(campaign)

    # Hakuna recipients bado – zero counts
    return CampaignSummary.model_validate(
        {
            "id": campaign.id,
            "tenant_id": campaign.tenant_id,
            "sender_profile_id": campaign.sender_profile_id,
            "name": campaign.name,
            "status": campaign.status,
            "total_recipients": 0,
            "valid_recipients": 0,
            "invalid_recipients": 0,
            "pending_recipients": 0,
            "created_at": campaign.created_at,
            "updated_at": campaign.updated_at,
        }
    )


# ---------------------------------------------------------------------------
# POST /api/campaigns/{id}/recipients/bulk - add recipients
# ---------------------------------------------------------------------------


@router.post("/{campaign_id}/recipients/bulk", status_code=status.HTTP_201_CREATED)
def add_recipients_bulk(
    campaign_id: str,
    payload: BulkRecipientsCreate,
    db: Session = Depends(get_db),  # noqa: B008 - FastAPI dependency injection pattern
):
    campaign = _get_campaign_by_id(db, campaign_id)
    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found",
        )

    # Deduplicate phones kwa level ya server pia
    raw_phones: list[str] = []
    for p in payload.raw_phones:
        if not p:
            continue
        s = p.strip()
        if not s:
            continue
        raw_phones.append(s)

    unique_phones = list(dict.fromkeys(raw_phones))

    added = 0
    for phone in unique_phones:
        r = CampaignRecipient(
            campaign_id=campaign.id,
            raw_phone=phone,
            normalized_phone=None,  # itawekwa na ValidationService
            validation_status=ValidationStatus.PENDING,
            validation_error_code=None,
            is_whatsapp_user=None,
        )
        db.add(r)
        added += 1

    db.commit()

    return {"ok": True, "added": added}


# ---------------------------------------------------------------------------
# GET /api/campaigns/{id} - summary
# ---------------------------------------------------------------------------


@router.get("/{campaign_id}", response_model=CampaignSummary)
def get_campaign_summary(
    campaign_id: str,
    db: Session = Depends(get_db),  # noqa: B008 - FastAPI dependency injection pattern
):
    """
    Rudisha muhtasari wa campaign mmoja:
    - Status
    - Count ya recipients (total/valid/invalid/pending)
    """
    campaign = _get_campaign_by_id(db, campaign_id)
    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found",
        )

    # Aggregate counts
    total = (
        db.query(func.count(CampaignRecipient.id)).filter(CampaignRecipient.campaign_id == campaign.id).scalar() or 0
    )
    valid = (
        db.query(func.count(CampaignRecipient.id))
        .filter(
            CampaignRecipient.campaign_id == campaign.id,
            CampaignRecipient.validation_status == ValidationStatus.VALID,
        )
        .scalar()
        or 0
    )
    invalid = (
        db.query(func.count(CampaignRecipient.id))
        .filter(
            CampaignRecipient.campaign_id == campaign.id,
            CampaignRecipient.validation_status == ValidationStatus.INVALID,
        )
        .scalar()
        or 0
    )
    pending = (
        db.query(func.count(CampaignRecipient.id))
        .filter(
            CampaignRecipient.campaign_id == campaign.id,
            CampaignRecipient.validation_status == ValidationStatus.PENDING,
        )
        .scalar()
        or 0
    )

    # Tumia Pydantic model_validate na dict ili kumtuliza Pylance (no Column[...] type mismatch)
    return CampaignSummary.model_validate(
        {
            "id": campaign.id,
            "tenant_id": campaign.tenant_id,
            "sender_profile_id": campaign.sender_profile_id,
            "name": campaign.name,
            "status": campaign.status,
            "total_recipients": total,
            "valid_recipients": valid,
            "invalid_recipients": invalid,
            "pending_recipients": pending,
            "created_at": campaign.created_at,
            "updated_at": campaign.updated_at,
        }
    )


# ---------------------------------------------------------------------------
# POST /api/campaigns/{id}/validate - trigger validation
# ---------------------------------------------------------------------------


@router.post("/{campaign_id}/validate", status_code=status.HTTP_202_ACCEPTED)
async def validate_campaign_recipients(
    campaign_id: str,
    db: Session = Depends(get_db),  # noqa: B008 - FastAPI dependency injection pattern
):
    """
    Trigger validation ya recipients kwa campaign fulani.
    Hivi sasa inakimbia inline; baadaye unaweza kuihamisha background job.
    """
    campaign = _get_campaign_by_id(db, campaign_id)
    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found",
        )

    if campaign.status not in {
        CampaignStatus.DRAFT,
        CampaignStatus.READY_TO_VALIDATE,
        CampaignStatus.VALIDATING,
    }:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot validate campaign in status {campaign.status}",
        )

    service = ValidationService(db)
    await service.validate_campaign_recipients(str(campaign.id))

    # Reload to get updated status
    db.refresh(campaign)

    return {
        "ok": True,
        "campaign_id": str(campaign.id),
        "status": campaign.status,
    }
