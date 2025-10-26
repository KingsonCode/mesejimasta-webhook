# app/models/license_usage.py
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base  # hakikisha Base ipo (inayotumika na models zako)


class LicenseUsage(Base):
    __tablename__ = "license_usage"

    id: Mapped[int] = mapped_column(sa.BigInteger, primary_key=True, autoincrement=True)
    license_token: Mapped[str] = mapped_column(sa.Text, nullable=False)
    month_key: Mapped[str] = mapped_column(sa.String(7), nullable=False)  # "YYYY-MM"
    sent_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default="0")

    __table_args__ = (sa.UniqueConstraint("license_token", "month_key", name="uq_license_usage_token_month"),)
