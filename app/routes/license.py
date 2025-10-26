# app/routes/license.py
from __future__ import annotations

from typing import Any, cast

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.core.config import PLAN_META, VALID_PLANS, normalize_plan
from app.db.session import SessionLocal
from app.models.license import License
from app.services.license import get_license_by_key, save_license
from app.services.license_store import add_bound_device, set_plan_and_credits

router = APIRouter()


# ============================
# Models (request / response)
# ============================


class ActivateBody(BaseModel):
    license_token: str = Field(..., min_length=8)
    machine_id: str = Field(..., min_length=2)
    # Optional override; when omitted we use the license's current plan
    plan: str | None = None


class ActivateResponse(BaseModel):
    status: str = "ok"
    plan: str
    quota_total: int
    quota_used: int
    # Back-compat for old UIs
    quota_remaining: int
    device_limit: int | None


class UsageResponse(BaseModel):
    plan: str
    used: int
    # For Enterprise/flexible (limit=0), return None for limit + pct
    limit: int | None
    flexible: bool
    pct: int | None


# ============================
# POST /api/license/activate
# ============================


@router.post("/api/license/activate", response_model=ActivateResponse)
def activate_license(body: ActivateBody) -> ActivateResponse:
    # 1) Validate license
    lic = get_license_by_key(body.license_token)
    if not lic:
        raise HTTPException(status_code=401, detail="Invalid license")

    # 2) Resolve & normalize plan
    plan_in: str | None = body.plan or getattr(lic, "plan", None)
    plan = normalize_plan(plan_in) if plan_in else plan_in
    if not plan or plan not in VALID_PLANS:
        raise HTTPException(status_code=400, detail="Invalid plan")

    meta: dict[str, Any] = PLAN_META[plan]  # type: ignore[index]

    # 3) Enforce device limit while binding this machine
    raw_limit = meta.get("device_limit")
    if raw_limit is None:
        device_limit: int | None = None
    else:
        try:
            device_limit = int(raw_limit)
        except (TypeError, ValueError) as e:
            raise HTTPException(
                status_code=500,
                detail="Invalid plan device_limit configuration",
            ) from e

    ok = add_bound_device(
        license_token=body.license_token,
        machine_id=body.machine_id,
        device_limit=device_limit,
        plan=plan,  # already normalized
    )
    if not ok:
        raise HTTPException(status_code=403, detail="Device limit reached")

    # 4) Initialize quota_total once (do not touch quota_used)
    quota_total = int(getattr(lic, "quota_total", 0) or 0)
    if quota_total == 0:
        set_plan_and_credits(lic, plan)
        quota_total = int(getattr(lic, "quota_total", 0) or 0)

    # 5) Persist the current plan on the license
    cast(License, lic).plan = plan
    save_license(cast(License, lic))

    # 6) Compute remaining for UI
    quota_used = int(getattr(lic, "quota_used", 0) or 0)
    remaining = max(quota_total - quota_used, 0)

    return ActivateResponse(
        plan=plan,
        quota_total=quota_total,
        quota_used=quota_used,
        quota_remaining=remaining,  # back-compat for older UI
        device_limit=device_limit,
    )


# ============================
# GET /api/license/usage
# ============================


@router.get("/api/license/usage", response_model=UsageResponse)
def license_usage(
    license_token: str = Query(..., min_length=8, description="License token"),
) -> UsageResponse:
    # Pull a minimal projection directly (fast-path for dashboards)
    with SessionLocal() as db:
        row = (
            db.execute(
                text(
                    """
                SELECT plan, quota_used AS used, quota_total AS "limit"
                FROM licenses
                WHERE token = :token
                """
                ),
                {"token": license_token},
            )
            .mappings()
            .fetchone()
        )

        if not row:
            raise HTTPException(status_code=404, detail="License not found")

        plan = str(row["plan"])
        used = int(row["used"] or 0)
        limit_val = int(row["limit"] or 0)

        # 0 means “flexible” (Enterprise)
        flexible = limit_val == 0
        pct: int | None
        if flexible:
            pct = None
            limit_out: int | None = None
        else:
            limit_out = limit_val
            # guard divide-by-zero (shouldn’t happen with nonzero limit)
            pct = min(100, round(100 * used / max(1, limit_val)))

        return UsageResponse(
            plan=plan,
            used=used,
            limit=limit_out,
            flexible=flexible,
            pct=pct,
        )
