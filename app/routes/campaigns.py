# app/routes/campaigns.py
from __future__ import annotations

import os
import re
import time
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.core.config import (
    normalize_plan,
    plan_branding_required,
    plan_quota,
)
from app.services.license import LicenseError, verify_ms_license
from app.services.sender import enqueue_messages
from app.services.trial_guard import ensure_trial_remaining_or_403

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
    """
    Force footer for plans that require branding (e.g., Trial).
    Uses config-driven rule rather than hard-coding "Trial".
    """
    try:
        return plan_branding_required(plan)
    except ValueError:
        # Unknown plan will be rejected earlier; treat as False here to avoid double errors.
        return False


def _inject_footer(text: str, footer: str | None) -> str:
    return f"{text}\n\n{footer}" if footer else text


def _add_utm_if_trial(url: str, plan: str) -> str:
    """
    Add UTM only for Trial messages to help attribution.
    """
    try:
        canon_plan = normalize_plan(plan)
    except ValueError:
        canon_plan = plan

    if canon_plan != "Trial":
        return url
    if not url:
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
    """
    - Verifies Ed25519 signature using public key from env
    - Returns claims if valid
    - Enforces 'exp' and 'plan'
    """
    pk = _get_pubkey_b64()
    if not pk:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server license key missing",
        )

    # DEBUG traces (stdout)
    print("[send] env_has_key=", bool(pk))
    print(f"[send] body.license_token={(token[:16] + '...') if token else None!r} plan={req_plan!r}")

    try:
        claims = verify_ms_license(token, pk)
    except LicenseError:
        print("[send] verify_failed")
        # Be explicit about exception chaining (Ruff B904)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid license") from None

    print(f"[send] verified claims={claims}")

    # exp check (epoch seconds)
    now = int(time.time())
    if claims.get("exp") is not None:
        try:
            exp = int(claims["exp"])
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid license (bad exp)",
            ) from None
        if now >= exp:
            print(f"[send] reason=expired now={now} exp={exp}")
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid license (expired)")

    # plan must match (canonical)
    try:
        req_plan_canon = normalize_plan(req_plan)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown plan") from None

    token_plan = str(claims.get("plan") or "").strip()
    if token_plan != req_plan_canon:
        print(f"[send] reason=plan_mismatch token_plan={token_plan!r} req_plan={req_plan_canon!r}")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid license")

    return claims


# ------------ Optional local pre-check (brand/quota) ------------
def _enforce_before_send(
    plan: str,
    branding_opt_in: bool,
    used_this_month: int,
    batch_size: int,
) -> tuple[bool, str | None]:
    """
    Lightweight local enforcement to fail-fast before enqueue.
    NOTE: The *authoritative* gate remains ensure_trial_remaining_or_403(...)
    which persists/reads real usage. Here we just pre-check to avoid obvious failures.
    """
    # Canonicalize & load rules
    try:
        canon_plan = normalize_plan(plan)
    except ValueError:
        return False, "Unknown plan"

    quota = plan_quota(canon_plan)

    # Quota check
    if used_this_month + batch_size > quota:
        return False, f"Quota exceeded: {used_this_month}+{batch_size}>{quota}"

    # Branding check (e.g., Trial)
    if plan_branding_required(canon_plan) and not branding_opt_in:
        return False, "Branding required for this plan"

    return True, None


# ------------ Route ------------
@router.post("/api/campaigns/send")
async def send_campaign(req: SendRequest):
    # Validate license and canonicalize plan
    claims = _require_valid_license(req.license_token, req.plan)
    plan = normalize_plan(req.plan)

    # Identify user/device for server-side usage accounting
    user_id = str(claims.get("sub") or "dev-user")
    device_id = req.device_id

    batch_size = len(req.audience)

    # ---- Fast local pre-check (non-authoritative) ----
    # If you have a function to fetch current usage, plug it here.
    # For now we assume 0 (the authoritative guard is below).
    pre_ok, pre_err = _enforce_before_send(
        plan=plan,
        branding_opt_in=bool(req.branding_opt_in),
        used_this_month=0,  # <-- if you have usage, set it here
        batch_size=batch_size,
    )
    if not pre_ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pre_err)

    # ---- Authoritative gate: DB-backed usage/branding rules ----
    # This should increment/validate remaining credits and 403 when exceeded.
    ensure_trial_remaining_or_403(
        user_id=user_id, device_id=device_id, plan=plan, batch_size=batch_size, license_token=req.license_token
    )

    # ---- Footer logic (config-driven) ----
    must_force_footer = _force_footer(plan)
    footer = BRANDING_TRIAL if must_force_footer else (BRANDING_PRO if req.branding_opt_in else None)

    # ---- Build jobs ----
    jobs: list[dict[str, Any]] = []
    for row in req.audience:
        name = (row.name or "").strip()
        # Allow per-recipient message override; else template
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
                },
            }
        )

    # ---- Enqueue ----
    rate_mode: str = (req.rate_mode or "smart").strip().lower()
    enq_result = await enqueue_messages(jobs, rate_mode=rate_mode)

    return {
        "accepted": enq_result.accepted_count,
        "failed": enq_result.failed_count,
        "brandingApplied": bool(footer),
        "plan": plan,
    }
