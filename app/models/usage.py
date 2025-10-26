from __future__ import annotations

from sqlalchemy import Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

# Tumia Base ya kati kutoka session
from app.db.base import Base


class CampaignUsage(Base):
    __tablename__ = "campaign_usage"
    __table_args__ = (UniqueConstraint("user_id", "period", name="uq_campaign_usage_user_period"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    # YYYY-MM (7 chars)
    period: Mapped[str] = mapped_column(String(7), index=True, nullable=False)
    sent_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
