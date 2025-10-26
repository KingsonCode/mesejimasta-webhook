# app/services/license.py
from __future__ import annotations

import base64
import binascii
import json
from typing import Any

from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey
from sqlalchemy import select

from app.core.plan import (
    PLAN_DEVICE_LIMITS,
    PLAN_PRICES_TZS,
    PLAN_QUOTAS,
    VALID_PLANS,
    normalize_plan,
)

# ---- App deps (ensure these paths exist) ----
from app.db.session import SessionLocal
from app.models.license import License
from app.security.signing import sign_license  # Ed25519 signer

__all__ = [
    # crypto / tokens
    "LicenseError",
    "build_license_claims",
    "issue_license_token",
    "verify_ms_license",
    # db helpers
    "get_license_by_key",
    "save_license",
]

# ---------------------------
# Helpers
# ---------------------------


def _b64url_decode(s: str) -> bytes:
    s = s.strip()
    pad = "=" * ((4 - (len(s) % 4)) % 4)
    return base64.urlsafe_b64decode(s + pad)


def __this_period() -> str:
    # (YYYY-MM) using local time; imewekwa hapa ili kuepuka import loops
    import datetime as _dt

    now = _dt.datetime.now()
    return f"{now.year:04d}-{now.month:02d}"


class LicenseError(Exception):
    """Domain error for license verification."""


# ---------------------------
# Issue (claims -> jwt-like)
# ---------------------------


def build_license_claims(user_id: int, plan: str, device_id: str) -> dict[str, Any]:
    plan_norm = normalize_plan(plan)
    assert plan_norm in VALID_PLANS, f"Unknown plan: {plan}. Allowed: {sorted(VALID_PLANS)}"

    return {
        "sub": str(user_id),
        "plan": plan_norm,
        "quota": PLAN_QUOTAS[plan_norm],
        "max_devices": PLAN_DEVICE_LIMITS[plan_norm],
        "price_tzs": PLAN_PRICES_TZS.get(plan_norm),  # <- GET instead of []
        "device_id": device_id,
        "period": __this_period(),
    }


def issue_license_token(user_id: int, plan: str, device_id: str) -> str:
    claims = build_license_claims(user_id, plan, device_id)
    return sign_license(claims)


# ---------------------------
# Verify (Ed25519)
# ---------------------------


def verify_ms_license(token: str, public_key_b64: str) -> dict[str, Any]:
    """
    Verifies an Ed25519-signed token created by our `sign_license` utility.
    Returns the decoded payload (dict) on success, or raises LicenseError on failure.
    """
    t = token.strip()
    parts = t.split(".")
    if len(parts) != 3:
        raise LicenseError("Malformed token: expected 3 segments")

    h_seg, p_seg, s_seg = parts
    signing_input = f"{h_seg}.{p_seg}".encode("ascii")

    # Decode signature & public key
    try:
        signature = _b64url_decode(s_seg)
    except (ValueError, binascii.Error) as e:
        raise LicenseError("Signature base64 decoding error") from e

    try:
        pubkey_raw = _b64url_decode(public_key_b64)
    except (ValueError, binascii.Error) as e:
        raise LicenseError("Public key base64 decoding error") from e

    if len(pubkey_raw) != 32:
        raise LicenseError("Public key must be 32 bytes")

    # Verify signature before trusting payload
    try:
        VerifyKey(pubkey_raw).verify(signing_input, signature)
    except BadSignatureError as e:
        raise LicenseError("Signature verification failed") from e

    # Now decode header & payload JSON
    try:
        header_bytes = _b64url_decode(h_seg)
        payload_bytes = _b64url_decode(p_seg)
    except (ValueError, binascii.Error) as e:
        raise LicenseError("Token base64 segment decoding error") from e

    try:
        header = json.loads(header_bytes.decode("utf-8"))
        payload: dict[str, Any] = json.loads(payload_bytes.decode("utf-8"))
    except json.JSONDecodeError as e:
        raise LicenseError("Invalid token JSON") from e

    alg = str(header.get("alg", "")).upper()
    # Accept "ED25519" or JWT-style "EdDSA"
    if alg not in ("ED25519", "EDDSA"):
        raise LicenseError(f"Unsupported alg '{header.get('alg')}'")

    return payload


# ---------------------------
# DB helpers (used by routes)
# ---------------------------


def get_license_by_key(token: str) -> License | None:
    """Pata License kwa token (scalar_one_or_none)."""
    with SessionLocal() as db:
        return db.execute(select(License).where(License.token == token)).scalar_one_or_none()


def save_license(lic: License) -> None:
    """Hifadhi/huisha License (merge + commit)."""
    with SessionLocal() as db:
        db.merge(lic)
        db.commit()
