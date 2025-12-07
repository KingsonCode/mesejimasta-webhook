from __future__ import annotations

from uuid import uuid4

from sqlalchemy import Column, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String, nullable=False)

    # Optional: default sender for this tenant
    default_sender_profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey("sender_profiles.id"),
        nullable=True,
    )

    created_at = Column(DateTime, server_default=func.now())

    # One-to-many: tenant -> sender_profiles
    sender_profiles = relationship(
        "SenderProfile",
        back_populates="tenant",
        foreign_keys="SenderProfile.tenant_id",
    )

    # One-to-one: default sender
    default_sender_profile = relationship(
        "SenderProfile",
        foreign_keys=[default_sender_profile_id],
        uselist=False,
    )
