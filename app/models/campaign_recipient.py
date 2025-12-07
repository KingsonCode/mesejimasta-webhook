from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.enums import ValidationStatus
from app.db.base import Base


class CampaignRecipient(Base):
    __tablename__ = "campaign_recipients"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # I-match Campaign.id (String, si UUID)
    campaign_id = Column(
        String,
        ForeignKey("campaigns.id"),
        nullable=False,
    )

    raw_phone = Column(String, nullable=False)
    normalized_phone = Column(String, nullable=True)

    validation_status = Column(
        String,
        nullable=False,
        default=(ValidationStatus.PENDING.value if hasattr(ValidationStatus, "value") else "PENDING"),
    )

    validation_error_code = Column(String, nullable=True)
    is_whatsapp_user = Column(Boolean, nullable=True)

    created_at = Column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    campaign = relationship(
        "Campaign",
        back_populates="recipients",
    )
