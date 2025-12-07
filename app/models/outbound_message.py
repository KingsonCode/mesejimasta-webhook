# mesejimasta_site/webhook/app/models/outbound_message.py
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

from app.core.enums import MessageStatus
from app.db.base import Base


class OutboundMessage(Base):
    __tablename__ = "outbound_messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)

    campaign_id = Column(UUID(as_uuid=True), ForeignKey("campaigns.id"), nullable=False)
    recipient_id = Column(UUID(as_uuid=True), ForeignKey("campaign_recipients.id"), nullable=False)
    sender_profile_id = Column(UUID(as_uuid=True), ForeignKey("sender_profiles.id"), nullable=False)

    wa_message_id = Column(String, nullable=True)
    status = Column(
        Enum(MessageStatus, native_enum=False),
        nullable=False,
        default=MessageStatus.PENDING,
    )
    error_code = Column(String, nullable=True)
    error_details = Column(Text, nullable=True)

    created_at = Column(DateTime, server_default=func.now())
    sent_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    campaign = relationship("Campaign")
    recipient = relationship("CampaignRecipient")
    sender_profile = relationship("SenderProfile")
