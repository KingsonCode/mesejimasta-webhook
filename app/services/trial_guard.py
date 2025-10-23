# app/services/trial_guard.py
from __future__ import annotations

import os
from datetime import datetime
from typing import cast

import sqlalchemy as sa
from fastapi import HTTPException, status
from sqlalchemy.dialects.postgresql import insert as pg_insert  # Postgres upsert

from app.core.config import normalize_plan, plan_quota
from app.db.session import SessionLocal
from app.models.license_usage import LicenseUsage


def _month_key(ts: datetime | None = None) -> str:
    """Rudisha key ya mwezi kama 'YYYY-MM' (UTC)."""
    ts = ts or datetime.utcnow()
    return ts.strftime("%Y-%m")


def get_month_usage(*, license_token: str, month_key: str) -> int:
    """Soma matumizi ya mwezi huu kwa license_token fulani."""
    with SessionLocal() as s:
        row = s.execute(
            sa.select(LicenseUsage.sent_count).where(
                LicenseUsage.license_token == license_token,
                LicenseUsage.month_key == month_key,
            )
        ).scalar_one_or_none()
        return int(row or 0)


def increment_month_usage(*, license_token: str, month_key: str, by: int) -> None:
    """Ongeza matumizi ya mwezi huu (atomically) kwa kutumia Postgres ON CONFLICT."""
    with SessionLocal() as s:
        # Pylance-friendly: cast __table__ to sa.Table
        tbl = cast(sa.Table, LicenseUsage.__table__)  # type: ignore[attr-defined]

        stmt = pg_insert(tbl).values(
            license_token=license_token,
            month_key=month_key,
            sent_count=0,
        )
        upsert = stmt.on_conflict_do_update(
            index_elements=[tbl.c.license_token, tbl.c.month_key],
            set_={"sent_count": tbl.c.sent_count + by},
        )
        s.execute(upsert)
        s.commit()


def ensure_trial_remaining_or_403(
    *,
    user_id: str,
    device_id: str | None,
    plan: str,
    batch_size: int = 1,
    license_token: str | None = None,  # pendekezo: pitisha token hapa kwa uhasibu sahihi
) -> None:
    """
    Gate ya production:
      - MM_TRIAL_BYPASS=1  → ruka ukaguzi (dev only)
      - Canonicalize plan + pata quota
      - Kaunta per-license kwa mwezi (ukiwa na license_token)
      - 403 ikiwa (used + batch_size) > quota
      - Hifadhi increment atomically
    """
    if os.getenv("MM_TRIAL_BYPASS") == "1":
        return

    canon = normalize_plan(plan)
    quota = plan_quota(canon)

    # Bila license_token, hatuwezi ku-log matumizi per-license.
    # Kwa sasa tunarudi mapema (allow) ili tusivunje flow; unaweza kubadilisha hii kuwa 403
    # kama unataka kulazimisha token kila wakati.
    if not license_token:
        return

    month = _month_key()
    used = get_month_usage(license_token=license_token, month_key=month)

    if used + batch_size > quota:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Quota exceeded: {used}+{batch_size}>{quota}",
        )

    increment_month_usage(license_token=license_token, month_key=month, by=batch_size)
