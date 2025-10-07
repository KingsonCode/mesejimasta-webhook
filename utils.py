# utils.py
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import smtplib
from email.message import EmailMessage

import boto3
from botocore.config import Config
from werkzeug.security import check_password_hash, generate_password_hash

# ====== Secrets / Config ======
SECRET = os.getenv("LICENSE_SIGNING_SECRET", "dev-secret")

# R2 / CDN config
# R2_ENDPOINT mfano: https://<account>.r2.cloudflarestorage.com  (USIweke bucket hapa)
R2_ENDPOINT = os.getenv("R2_ENDPOINT")
R2_REGION = (os.getenv("R2_REGION", "auto") or "auto").strip().lower()  # R2 hupenda "auto" (lowercase)
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY")
R2_BUCKET = os.getenv("R2_BUCKET", "mesejimasta")

# Ruhusu majina yote mawili; tumia R2_PUBLIC_BASE kama primary
CDN_BASE = os.getenv("R2_PUBLIC_BASE") or os.getenv("R2_PUBLIC_BASEURL") or "https://cdn.mesejimasta.com"

# Toggle: ondoa ResponseContentDisposition wakati wa staging/smoke
DISABLE_RESP_DISP = os.getenv("DISABLE_RESP_DISP", "").lower() in {"1", "true", "yes"}


# ====== Password helpers ======
def make_password_hash(raw: str) -> str:
    return generate_password_hash(raw)


def verify_password_hash(raw: str, hashed: str) -> bool:
    return check_password_hash(hashed, raw)


# ====== License signing ======
def sign_license(payload: str) -> str:
    sig = hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(payload.encode() + b"." + sig).decode()


# ====== R2 helpers ======
def _endpoint_url(val: str | None) -> str | None:
    """Normalize R2 endpoint to a full URL or return None."""
    if not val:
        return None
    v = val.strip()
    if v.startswith("http://") or v.startswith("https://"):
        return v
    return f"https://{v}"


def _s3_client():
    """
    Boto3 client configured for Cloudflare R2:
    - SigV4
    - Virtual-hosted style (https://<bucket>.<account>.r2.cloudflarestorage.com)
    - Region 'auto'
    """
    return boto3.client(
        "s3",
        endpoint_url=_endpoint_url(R2_ENDPOINT),  # e.g. https://<account>.r2.cloudflarestorage.com
        aws_access_key_id=R2_ACCESS_KEY_ID,
        aws_secret_access_key=R2_SECRET_ACCESS_KEY,
        region_name=R2_REGION,  # "auto"
        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
    )


# ====== Downloads presign (GET only) ======
def presign_installer(platform: str, expires: int = 3600) -> str:
    """
    Return a single presigned GET URL. Avoid HEAD; kwa smoke tumia short GET (timeout).
    """
    key_map = {
        "windows": "downloads/MesejiMasta-Setup.exe",
        "macos": "downloads/MesejiMasta-mac.dmg",
        "linux": "downloads/mesejimasta-linux.AppImage",
    }
    key = key_map.get(platform, key_map["windows"])

    # CDN fallback kama hakuna R2 creds
    if not (R2_ENDPOINT and R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY and R2_BUCKET):
        filename = key.split("/", 1)[1]
        return f"{CDN_BASE}/downloads/{filename}"

    s3 = _s3_client()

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


# ====== Email ======
def send_onboarding_email(to_email: str, license_token: str) -> None:
    """Tuma onboarding email; no-op ikiwa env za SMTP hazijajazwa."""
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

    with smtplib.SMTP(host, port) as s:
        s.starttls()
        s.login(user, pwd)
        s.send_message(msg)
