from __future__ import annotations

from uuid import uuid4

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    ForeignKey,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.enums import CampaignStatus
from app.db.base import Base


class Campaign(Base):
    __tablename__ = "campaigns"

    # Tumia string plain kwa ID (inayo-match str(uuid4()))
    id = Column(
        String,  # SQLite itahifadhi kama TEXT; Postgres kama VARCHAR
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id"),
        nullable=False,
    )

    sender_profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("sender_profiles.id"),
        nullable=False,
    )

    name = Column(String, nullable=False)
    message_template_name = Column(String, nullable=True)

    message_body = Column(
        Text,
        nullable=False,
        default="",
    )

    status = Column(
        Enum(CampaignStatus, native_enum=False),
        nullable=False,
        default=CampaignStatus.DRAFT,
    )

    scheduled_at = Column(DateTime, nullable=True)

    created_at = Column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    tenant = relationship("Tenant", backref="campaigns")
    sender_profile = relationship("SenderProfile", backref="campaigns")

    recipients = relationship(
        "CampaignRecipient",
        back_populates="campaign",
        cascade="all, delete-orphan",
    )
