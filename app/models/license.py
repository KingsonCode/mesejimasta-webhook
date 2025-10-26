# app/models/license.py
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class License(Base):
    __tablename__ = "licenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token: Mapped[str] = mapped_column(String(512), unique=True, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    plan: Mapped[str] = mapped_column(String(32), nullable=False)

    # NEW canonical fields (match migration)
    quota_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quota_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("token", name="uq_licenses_token"),)

    def __repr__(self) -> str:
        return (
            f"<License id={self.id} user_id={self.user_id} plan={self.plan} "
            f"quota_total={self.quota_total} quota_used={self.quota_used}>"
        )
