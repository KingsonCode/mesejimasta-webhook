# app/routes/admin.py
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select

from app.core.config import VALID_PLANS, normalize_plan
from app.db.session import SessionLocal
from app.models.license import License

# LicenseDevice ni optional; tukikosa model hiyo, metric ya devices itakuwa None.
try:
    from app.models.license_device import LicenseDevice  # type: ignore
except Exception:  # noqa: BLE001
    LicenseDevice = None  # type: ignore[assignment]

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _parse_plan_filter(plan_param: str | None) -> list[str] | None:
    """
    Rudisha list ya mipango halali (normalized) au None kama hakuna filter.
    Inakubali comma-separated values (mfano: "ProSolo,ProBiz").
    """
    if not plan_param:
        return None
    raw = [p.strip() for p in plan_param.split(",") if p.strip()]
    if not raw:
        return None

    normalized: list[str] = []
    for p in raw:
        np = normalize_plan(p)
        if np not in VALID_PLANS:
            raise HTTPException(status_code=400, detail=f"Invalid plan: {p}")
        normalized.append(np)

    # Ondoa duplicates kwa kuheshimu mpangilio wa kwanza uliotumwa.
    seen: set[str] = set()
    deduped = [x for x in normalized if not (x in seen or seen.add(x))]
    return deduped


@router.get("/metrics")
def admin_metrics(
    plan: Annotated[str | None, Query(description="e.g. ProSolo,ProBiz")] = None,
):
    """
    Rudisha metrics za admin, zikiwa na optional filter ya plan (?plan=ProSolo,ProBiz).
    Inatoa:
      - totals.licenses
      - totals.devices (None kama model haipo)
      - totals.messages_sent (None kama model/join haipo)
    """
    plan_filter = _parse_plan_filter(plan)

    with SessionLocal() as db:
        # --- Licenses ---
        stmt_licenses = select(func.count(License.id))
        if plan_filter:
            stmt_licenses = stmt_licenses.where(License.plan.in_(plan_filter))
        total_licenses = db.execute(stmt_licenses).scalar_one()

        # --- Devices (optional) ---
        total_devices: int | None = None
        if LicenseDevice is not None:
            # LicenseDevice ipo => tunaweza kutumia attributes zake moja kwa moja.
            stmt_devices = select(func.count(LicenseDevice.id))
            if plan_filter and hasattr(LicenseDevice, "plan"):
                stmt_devices = stmt_devices.where(LicenseDevice.plan.in_(plan_filter))
            total_devices = db.execute(stmt_devices).scalar_one()

        # --- Messages sent / usage (optional) ---
        total_messages: int | None = None
        try:
            from app.models.campaign_usage import CampaignUsage  # type: ignore

            # Kiasi cha ujumbe: SUM(messages_sent)
            stmt_msgs = select(func.coalesce(func.sum(CampaignUsage.messages_sent), 0))

            if plan_filter:
                if hasattr(CampaignUsage, "plan"):
                    # Ikiwa jedwali lina kolamu 'plan', tumia moja kwa moja.
                    stmt_msgs = stmt_msgs.where(CampaignUsage.plan.in_(plan_filter))
                elif hasattr(CampaignUsage, "license_id"):
                    # Vinginevyo, join na License kwa filter ya plan.
                    stmt_msgs = (
                        select(func.coalesce(func.sum(CampaignUsage.messages_sent), 0))
                        .select_from(CampaignUsage)
                        .join(License, CampaignUsage.license_id == License.id)
                        .where(License.plan.in_(plan_filter))
                    )

            total_messages = db.execute(stmt_msgs).scalar_one()
        except Exception:  # noqa: BLE001
            # Kama model/join haipo au kuna schema tofauti, rudisha None
            total_messages = None

    return {
        "filters": {"plan": plan_filter or "ALL"},
        "totals": {
            "licenses": total_licenses,
            "devices": total_devices,
            "messages_sent": total_messages,
        },
    }
