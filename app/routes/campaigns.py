# app/routes/campaigns.py
from __future__ import annotations

import os
import re
import time
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.services.license import LicenseError, verify_ms_license
from app.services.sender import enqueue_messages
from app.services.trial_guard import ensure_trial_remaining_or_403

router = APIRouter()


# ------------ Models ------------
class AudienceItem(BaseModel):
    phone: str
    name: str | None = None
    short_url: str | None = None
    message: str | None = None  # (optional) direct message


class SendRequest(BaseModel):
    license_token: str
    plan: str  # "Trial" | "ProSolo" | "ProBiz" | "ProElite"
    branding_opt_in: bool | None = False
    locale: str | None = "sw"
    message_template: str  # raw message with {{name}}, {{short_url}}
    audience: list[AudienceItem]
    rate_mode: str | None = "smart"
    device_id: str | None = None  # carried in payload; modelled here


# ------------ Branding / helpers ------------
BRANDING_TRIAL = "— Imesambazwa kwa msaada wa MesejiMasta™"
BRANDING_PRO = "— Imesambazwa kwa msaada wa MesejiMasta™"


def force_footer(plan: str) -> bool:
    return plan == "Trial"


def inject_footer(text: str, footer: str | None) -> str:
    return f"{text}\n\n{footer}" if footer else text


def add_utm_if_present(url: str, plan: str) -> str:
    if plan != "Trial":
        return url
    if "utm_source=" in url:
        return url
    if re.match(r"^https?://", url):
        joiner = "&" if "?" in url else "?"
        return f"{url}{joiner}utm_source=trial_msg&utm_medium=footer&utm_campaign=free100"
    return url


def render_template(tpl: str, variables: dict[str, str]) -> str:
    out = tpl
    for k, v in variables.items():
        out = out.replace(f"{{{{{k}}}}}", v or "")
    return out


# ------------ License gate ------------
def _get_pubkey_b64() -> str:
    return (os.getenv("LICENSE_PUBLIC_KEY_B64") or os.getenv("PUBLIC_KEY_B64") or "").strip()


def _require_valid_license(token: str, req_plan: str) -> dict[str, Any]:
    """
    - Verifies Ed25519 signature (header.payload) using public key from env
    - Returns claims (payload) if valid
    - Enforces 'exp' and 'plan'
    """
    pk = _get_pubkey_b64()
    if not pk:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server license key missing",
        )

    # DEBUG traces
    print("[send] env_has_key=", bool(pk))
    print(f"[send] body.license_token={(token[:16] + '...') if token else None!r} plan={req_plan!r}")

    try:
        claims = verify_ms_license(token, pk)
    except LicenseError:
        print("[send] verify_failed")
        # Ruff B904: be explicit about exception chaining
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

    # plan must match
    token_plan = str(claims.get("plan") or "").strip()
    if token_plan != (req_plan or "").strip():
        print(f"[send] reason=plan_mismatch token_plan={token_plan!r} req_plan={req_plan!r}")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid license")

    return claims


# ------------ Route ------------
@router.post("/api/campaigns/send")
async def send_campaign(req: SendRequest):
    claims = _require_valid_license(req.license_token, req.plan)

    # Derive identity for trial check (prefer JWT 'sub'; fallback)
    user_id = str(claims.get("sub") or "dev-user")
    device_id = req.device_id
    plan = req.plan

    # Dev/real gate (bypass via MM_TRIAL_BYPASS=1)
    ensure_trial_remaining_or_403(user_id=user_id, device_id=device_id, plan=plan)

    # Single source of truth: the guard above.
    # (Removed brittle JWT claims["quota_remaining"] <= 0 check.)

    is_force = force_footer(req.plan)
    footer = BRANDING_TRIAL if is_force else (BRANDING_PRO if req.branding_opt_in else None)

    jobs: list[dict[str, Any]] = []
    for row in req.audience:
        name = (row.name or "").strip()
        short_url = (row.short_url or "").strip()
        if short_url:
            short_url = add_utm_if_present(short_url, req.plan)

        text = render_template(
            req.message_template,
            {
                "name": name,
                "short_url": short_url,
            },
        )
        final_text = inject_footer(text, footer)

        jobs.append(
            {
                "to": row.phone,
                "body": final_text,
                "meta": {
                    "plan": req.plan,
                    "branding": bool(footer),
                    "locale": req.locale,
                    "ts": datetime.utcnow().isoformat() + "Z",
                },
            }
        )

    rate_mode: str = req.rate_mode or "smart"
    enq_result = await enqueue_messages(jobs, rate_mode=rate_mode)

    return {
        "accepted": enq_result.accepted_count,
        "failed": enq_result.failed_count,
        "brandingApplied": bool(footer),
        "plan": req.plan,
    }
