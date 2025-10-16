# mesejimasta_site/webhook/utils.py
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import smtplib
from email.message import EmailMessage

# ====== Password hashing (Werkzeug) ======
try:
    from werkzeug.security import check_password_hash, generate_password_hash
except ImportError:  # optional dependency fallback
    check_password_hash = None  # type: ignore[assignment]
    generate_password_hash = None  # type: ignore[assignment]

# ====== S3/R2 (optional) ======
try:
    import boto3  # type: ignore
    from botocore.config import Config  # type: ignore
except ImportError:  # if not installed in some envs (e.g., local, tests)
    boto3 = None  # type: ignore[assignment]
    Config = None  # type: ignore[assignment]

__all__ = [
    "make_password_hash",
    "verify_password_hash",
    "sign_license",
    "presign_installer",
    "send_onboarding_email",
    "e164_tz",
]

# ====== Secrets / Config ======
SECRET = os.getenv("LICENSE_SIGNING_SECRET", "dev-secret")

# R2 / CDN config
# R2_ENDPOINT mfano: https://<account>.r2.cloudflarestorage.com  (USIweke bucket hapa)
R2_ENDPOINT = os.getenv("R2_ENDPOINT")
R2_REGION = (os.getenv("R2_REGION", "auto") or "auto").strip().lower()  # R2 hupenda "auto"
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY")
R2_BUCKET = os.getenv("R2_BUCKET", "mesejimasta")

# Ruhusu majina yote mawili; tumia R2_PUBLIC_BASE kama primary
CDN_BASE = os.getenv("R2_PUBLIC_BASE") or os.getenv("R2_PUBLIC_BASEURL") or "https://cdn.mesejimasta.com"

# Toggle: ondoa ResponseContentDisposition wakati wa staging/smoke
DISABLE_RESP_DISP = os.getenv("DISABLE_RESP_DISP", "").lower() in {"1", "true", "yes"}


# =========================
#  Password helpers
# =========================
def make_password_hash(raw: str) -> str:
    if not generate_password_hash:
        raise RuntimeError("werkzeug.security.generate_password_hash is not available")
    return generate_password_hash(raw)


def verify_password_hash(raw: str, hashed: str) -> bool:
    if not check_password_hash:
        raise RuntimeError("werkzeug.security.check_password_hash is not available")
    return check_password_hash(hashed, raw)


# =========================
#  License signing (HMAC)
# =========================
def sign_license(payload: str) -> str:
    """
    Sahihi rahisi ya HMAC-SHA256: inarudisha base64url(payload + '.' + signature_bytes)
    NB: Kwa production ya muda mrefu, mnahamia Ed25519 → hii ibaki kama fallback/dev.
    """
    sig = hmac.new(SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).digest()
    token = base64.urlsafe_b64encode(payload.encode("utf-8") + b"." + sig).decode("utf-8")
    return token


# =========================
#  Helpers (R2/CDN)
# =========================
def _endpoint_url(val: str | None) -> str | None:
    """Normalize R2 endpoint to a full URL or return None."""
    if not val:
        return None
    v = val.strip()
    if v.startswith(("http://", "https://")):
        return v
    return f"https://{v}"


def _s3_client():
    """
    Boto3 client configured for Cloudflare R2:
    - SigV4
    - Virtual-hosted style (https://<bucket>.<account>.r2.cloudflarestorage.com)
    - Region 'auto'
    """
    if not (boto3 and Config):
        return None
    return boto3.client(
        "s3",
        endpoint_url=_endpoint_url(R2_ENDPOINT),  # e.g. https://<account>.r2.cloudflarestorage.com
        aws_access_key_id=R2_ACCESS_KEY_ID,
        aws_secret_access_key=R2_SECRET_ACCESS_KEY,
        region_name=R2_REGION,  # "auto"
        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
    )


def _cdn_url_for_key(key: str) -> str:
    """Geuza S3 key (e.g. downloads/MesejiMasta-Setup.exe) → CDN URL."""
    # Ondoa slashes za mwanzo ili tusipate // kwenye URL
    key = key.lstrip("/")
    return f"{CDN_BASE}/{key}"


# =========================
#  Downloads presign (GET)
# =========================
def presign_installer(platform: str, expires: int = 3600) -> str:
    """
    Rudi presigned GET URL kwa installer. Kipaumbele:
      1) R2 presigned url ikiwa creds + bucket zipo
      2) Vinginevyo CDN ya public

    platform: "windows" | "macos" | "linux" (default -> "windows")
    """
    key_map = {
        "windows": "downloads/MesejiMasta-Setup.exe",
        "macos": "downloads/MesejiMasta-mac.dmg",
        "linux": "downloads/mesejimasta-linux.AppImage",
    }
    key = key_map.get(platform.lower(), key_map["windows"])

    # CDN fallback kama hakuna R2 creds au boto3
    if not (R2_ENDPOINT and R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY and R2_BUCKET and boto3 and Config):
        return _cdn_url_for_key(key)

    s3 = _s3_client()
    if s3 is None:
        return _cdn_url_for_key(key)

    params = {"Bucket": R2_BUCKET, "Key": key}
    # Baadhi ya setups za R2 hurudisha 400 kwa ranged GET endapo header hii ipo;
    # kwa staging/smoke weka DISABLE_RESP_DISP=1 ili kuiondoa.
    if not DISABLE_RESP_DISP:
        params["ResponseContentDisposition"] = "attachment"

    # MUHIMU: usiongeze query params BAADA ya kusaini (SigV4 itavunjika)
    url = s3.generate_presigned_url(
        "get_object",
        Params=params,
        ExpiresIn=expires,
        HttpMethod="GET",
    )
    return url


# =========================
#  Email (SMTP)
# =========================
def send_onboarding_email(to_email: str, license_token: str) -> None:
    """
    Tuma onboarding email; no-op ikiwa env za SMTP hazijajazwa.
    Env:
      SMTP_HOST, SMTP_PORT (587), SMTP_USER, SMTP_PASS, SMTP_FROM
    """
    host = os.getenv("SMTP_HOST")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER")
    pwd = os.getenv("SMTP_PASS")
    sender = os.getenv("SMTP_FROM", "MesejiMasta <no-reply@mesejimasta.com>")

    if not (host and user and pwd):
        return  # dev/staging no-op

    msg = EmailMessage()
    msg["Subject"] = "Karibu MesejiMasta — Ofa ya Meseji 100 Bure"
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(
        f"""Habari!

Asante kwa kujisajili MesejiMasta. Huu hapa ni license token yako ya trial (100 meseji):

{license_token}

Hatua za kuanza:
1) Pakua na weka programu (Windows/macOS/Linux)
2) Ingia > Activate > Bandika token hapo juu
3) Anza kutuma meseji zako za majaribio

Baraka,
— Timu ya MesejiMasta
"""
    )

    try:
        with smtplib.SMTP(host, port, timeout=15) as s:
            s.starttls()
            s.login(user, pwd)
            s.send_message(msg)
    except (smtplib.SMTPException, OSError, TimeoutError):
        # Kimya kimya kwa sasa (unaweza kubadili uweke logging)
        return


# =========================
#  Phone utils (TZ → E.164)
# =========================
def e164_tz(raw: str | None) -> str | None:
    """
    Geuza namba ya Tanzania kuwa E.164 (+255XXXXXXXXX).
    Sheria:
      - '0XXXXXXXXX' → '+255XXXXXXXXX'
      - '255XXXXXXXXX' → '+255XXXXXXXXX'
      - '+255XXXXXXXXX' → '+255XXXXXXXXX'
      - Ikiwa imebaki tarakimu 9, chukulia ni TZ local → ongeza +255
      - Vinginevyo, rudi None
    """
    if not raw:
        return None

    # Ondoa zisizo tarakimu
    s = re.sub(r"\D", "", raw)
    if not s:
        return None

    if s.startswith("0") and len(s) >= 10:
        # Ondoa 0 ya mwanzo, weka 255
        s = "255" + s[1:]

    if raw.strip().startswith("+") and s.startswith("255"):
        return "+" + s

    if s.startswith("255") and len(s) == 12:
        return "+" + s

    # Local TZ: 9 digits → ongeza +255
    if len(s) == 9:
        return "+255" + s

    return None
