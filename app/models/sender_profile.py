from __future__ import annotations

from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    String,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.enums import SenderType
from app.db.base import Base


class SenderProfile(Base):
    __tablename__ = "sender_profiles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)

    # shared: tenant_id can be NULL (global shared sender)
    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id"),
        nullable=True,
    )

    # aina ya sender (WHATSAPP_CLOUD, n.k.)
    type = Column(
        Enum(SenderType, native_enum=False),
        nullable=False,
    )

    # WhatsApp Cloud configuration
    waba_id = Column(String, nullable=True)
    phone_number_id = Column(String, nullable=False)
    display_phone_number = Column(String, nullable=False)
    display_name = Column(String, nullable=True)

    # Kwa sasa plain string – baadaye unaweza kuihamishia secret manager
    access_token = Column(String, nullable=False)

    is_active = Column(Boolean, nullable=False, default=True)
    is_default_for_tenant = Column(Boolean, nullable=False, default=False)

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Many-to-one: sender_profile -> tenant
    tenant = relationship(
        "Tenant",
        back_populates="sender_profiles",
        foreign_keys=[tenant_id],
    )
