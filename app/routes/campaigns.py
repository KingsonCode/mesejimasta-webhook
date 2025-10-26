# app/routes/campaigns.py
from __future__ import annotations

import os
import re
import time
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text

from app.core.config import (
    normalize_plan,
    plan_branding_required,
    plan_quota,  # inatumika kwenye helper ya tests
)
from app.db.session import SessionLocal
from app.services.license import LicenseError, verify_ms_license
from app.services.sender import enqueue_messages

__all__ = ["send_campaign", "_enforce_before_send"]  # saidia Pylance kuona symbol ya test

router = APIRouter()


# ------------ Models ------------
class AudienceItem(BaseModel):
    phone: str
    name: str | None = None
    short_url: str | None = None
    message: str | None = None  # (optional) direct message override


class SendRequest(BaseModel):
    license_token: str
    plan: str  # "Trial" | "ProSolo" | "ProBiz" | "ProElite" | "BizMax"
    branding_opt_in: bool | None = False
    locale: str | None = "sw"
    message_template: str  # raw message with {{name}}, {{short_url}}
    audience: list[AudienceItem]
    rate_mode: str | None = "smart"
    device_id: str | None = None  # if client sends it


# ------------ Branding / helpers ------------
BRANDING_TRIAL = "— Imesambazwa kwa msaada wa MesejiMasta™"
BRANDING_PRO = "— Imesambazwa kwa msaada wa MesejiMasta™"


def _force_footer(plan: str) -> bool:
    try:
        return plan_branding_required(plan)
    except ValueError:
        return False


def _inject_footer(text_: str, footer: str | None) -> str:
    return f"{text_}\n\n{footer}" if footer else text_


def _add_utm_if_trial(url: str, plan: str) -> str:
    try:
        canon_plan = normalize_plan(plan)
    except ValueError:
        canon_plan = plan
    if canon_plan != "Trial" or not url:
        return url
    if "utm_source=" in url:
        return url
    if re.match(r"^https?://", url):
        joiner = "&" if "?" in url else "?"
        return f"{url}{joiner}utm_source=trial_msg&utm_medium=footer&utm_campaign=free100"
    return url


def _render_template(tpl: str, variables: dict[str, str]) -> str:
    out = tpl
    for k, v in variables.items():
        out = out.replace(f"{{{{{k}}}}}", v or "")
    return out


# ------------ License gate ------------
def _get_pubkey_b64() -> str:
    return (os.getenv("LICENSE_PUBLIC_KEY_B64") or os.getenv("PUBLIC_KEY_B64") or "").strip()


def _require_valid_license(token: str, req_plan: str) -> dict[str, Any]:
    pk = _get_pubkey_b64()
    if not pk:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server license key missing")

    print("[send] env_has_key=", bool(pk))
    print(f"[send] body.license_token={(token[:16] + '...') if token else None!r} plan={req_plan!r}")

    try:
        claims = verify_ms_license(token, pk)
    except LicenseError:
        print("[send] verify_failed")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid license") from None

    print(f"[send] verified claims={claims}")

    now = int(time.time())
    if claims.get("exp") is not None:
        try:
            exp = int(claims["exp"])
        except (TypeError, ValueError):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid license (bad exp)") from None
        if now >= exp:
            print(f"[send] reason=expired now={now} exp={exp}")
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid license (expired)")

    try:
        req_plan_canon = normalize_plan(req_plan)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown plan") from None

    token_plan = str(claims.get("plan") or "").strip()
    if token_plan != req_plan_canon:
        print(f"[send] reason=plan_mismatch token_plan={token_plan!r} req_plan={req_plan_canon!r}")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid license")

    return claims


# ------------ Tests helper (soft pre-checks) ------------
def _enforce_before_send(
    plan: str,
    branding_opt_in: bool,
    used_this_month: int,
    batch_size: int,
) -> tuple[bool, str | None]:
    """
    Lightweight pre-check used by unit tests:
    - Enforce branding for plans that require it
    - Enforce soft quota using plan_quota()
    NOTE: Authoritative gate is DB UPDATE ... WHERE ... RETURNING in _consume_quota_or_429.
    """
    try:
        canon_plan = normalize_plan(plan)
    except ValueError:
        return False, "Unknown plan"

    # Branding rule
    if plan_branding_required(canon_plan) and not branding_opt_in:
        return False, "Branding required for this plan"

    # Quota rule (soft/local)
    quota = plan_quota(canon_plan)
    if used_this_month + batch_size > quota:
        return False, f"Quota exceeded: {used_this_month}+{batch_size}>{quota}"

    return True, None


# ------------ Authoritative DB quota/device gates ------------
def _consume_quota_or_429(token: str, inc: int) -> tuple[int, int]:
    """
    Atomic quota consumption:
      - Enterprise/unlimited: quota_total = 0 → always allowed
      - Else: only allow when quota_used + inc <= quota_total
    Returns (used, limit) after the update.
    """
    inc = max(1, int(inc))
    with SessionLocal() as db:
        row = (
            db.execute(
                text(
                    """
                    UPDATE licenses
                    SET quota_used = quota_used + :inc
                    WHERE token = :token
                      AND (
                            quota_total = 0
                            OR quota_used + :inc <= quota_total
                          )
                    RETURNING quota_used, quota_total
                    """
                ),
                {"inc": inc, "token": token},
            )
            .mappings()
            .fetchone()
        )
        if not row:
            raise HTTPException(status_code=429, detail="Quota exceeded")
        db.commit()
        return int(row["quota_used"]), int(row["quota_total"])


def _enforce_device_limit_or_403(token: str) -> None:
    """
    Optional device-limit check. Only applies if licenses.max_devices > 0.
    Safe to no-op if table/column exists but you don't use it.
    """
    with SessionLocal() as db:
        rec = (
            db.execute(
                text(
                    """
                    SELECT
                      l.max_devices AS maxd,
                      COALESCE((
                        SELECT COUNT(*) FROM license_devices d WHERE d.license_token = :t
                      ), 0) AS bound
                    FROM licenses l
                    WHERE l.token = :t
                    """
                ),
                {"t": token},
            )
            .mappings()
            .fetchone()
        )
        if rec and rec["maxd"] and int(rec["maxd"]) > 0 and int(rec["bound"]) >= int(rec["maxd"]):
            raise HTTPException(status_code=403, detail="Device limit reached")


# ------------ Route ------------
@router.post("/api/campaigns/send")
async def send_campaign(req: SendRequest):
    # 1) Verify license + canonicalize plan
    claims = _require_valid_license(req.license_token, req.plan)
    plan = normalize_plan(req.plan)

    user_id = str(claims.get("sub") or "dev-user")  # kept for future audit
    device_id = req.device_id  # kept for future audit

    batch_size = len(req.audience)

    # 2) (Optional) Device gate first
    # _enforce_device_limit_or_403(req.license_token)

    # 3) Authoritative atomic quota consumption (replaces ensure_trial_remaining_or_403)
    used, limit = _consume_quota_or_429(req.license_token, batch_size)

    # 4) Footer logic
    must_force_footer = _force_footer(plan)
    footer = BRANDING_TRIAL if must_force_footer else (BRANDING_PRO if req.branding_opt_in else None)

    # 5) Build jobs
    jobs: list[dict[str, Any]] = []
    for row in req.audience:
        name = (row.name or "").strip()
        if row.message and row.message.strip():
            base_text = row.message.strip()
            short_url = (row.short_url or "").strip()
        else:
            short_url = (row.short_url or "").strip()
            if short_url:
                short_url = _add_utm_if_trial(short_url, plan)
            base_text = _render_template(
                req.message_template,
                {"name": name, "short_url": short_url},
            )
        final_text = _inject_footer(base_text, footer)
        jobs.append(
            {
                "to": row.phone,
                "body": final_text,
                "meta": {
                    "plan": plan,
                    "branding": bool(footer),
                    "locale": req.locale,
                    "ts": datetime.utcnow().isoformat() + "Z",
                    "user_id": user_id,
                    "device_id": device_id,
                },
            }
        )

    # 6) Enqueue
    rate_mode: str = (req.rate_mode or "smart").strip().lower()
    enq_result = await enqueue_messages(jobs, rate_mode=rate_mode)

    return {
        "accepted": enq_result.accepted_count,
        "failed": enq_result.failed_count,
        "brandingApplied": bool(footer),
        "plan": plan,
        # ✅ QA helpers — remove later if you prefer
        "used": used,
        "limit": limit,
    }
