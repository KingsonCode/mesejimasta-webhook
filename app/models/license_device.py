from __future__ import annotations

from sqlalchemy import Column, Integer, String, UniqueConstraint

from app.db.base import Base  # tumia Base ya project


class LicenseDevice(Base):
    __tablename__ = "license_devices"  # PLURAL

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)  # <-- HAKUNA ForeignKey hapa
    device_id = Column(String(255), nullable=False)
    plan = Column(String(64), nullable=False)

    __table_args__ = (UniqueConstraint("user_id", "device_id", name="uq_user_device"),)
