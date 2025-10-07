# utils.py
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import smtplib
from email.message import EmailMessage

import boto3
from werkzeug.security import check_password_hash, generate_password_hash

# ====== Secrets / Config ======
SECRET = os.getenv("LICENSE_SIGNING_SECRET", "dev-secret")

# R2 / CDN config
R2_ENDPOINT = os.getenv("R2_ENDPOINT")
R2_REGION = os.getenv("R2_REGION", "auto")
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY")
R2_BUCKET = os.getenv("R2_BUCKET", "mesejimasta")

# Ruhusu majina yote mawili; tumia R2_PUBLIC_BASE kama primary
CDN_BASE = os.getenv("R2_PUBLIC_BASE") or os.getenv("R2_PUBLIC_BASEURL") or "https://cdn.mesejimasta.com"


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
    return boto3.client(
        "s3",
        endpoint_url=_endpoint_url(R2_ENDPOINT),
        aws_access_key_id=R2_ACCESS_KEY_ID,
        aws_secret_access_key=R2_SECRET_ACCESS_KEY,
        region_name=R2_REGION,
    )


# ====== Downloads presign (GET only) ======
def presign_installer(platform: str, expires: int = 3600) -> str:
    """
    Return a single presigned GET URL. We avoid presigned HEAD because R2 often 400s it.
    For smoke probes, call GET with --range on this same URL.
    """
    # Canonical mapping ya majina/paths
    key_map = {
        "windows": ("downloads/MesejiMasta-Setup.exe", "MesejiMasta-Setup.exe"),
        "macos": ("downloads/MesejiMasta-mac.dmg", "MesejiMasta-mac.dmg"),
        "linux": ("downloads/mesejimasta-linux.AppImage", "mesejimasta-linux.AppImage"),
    }
    obj = key_map.get(platform, key_map["windows"])

    # Kama R2 creds hazipo, rudi CDN public URL
    if not (R2_ENDPOINT and R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY and R2_BUCKET):
        _, filename = obj
        return f"{CDN_BASE}/downloads/{filename}"

    s3 = _s3_client()
    key, _ = obj

    return s3.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": R2_BUCKET,
            "Key": key,
            "ResponseContentDisposition": "attachment",
        },
        ExpiresIn=expires,
        HttpMethod="GET",
    )


# ====== Email ======
def send_onboarding_email(to_email: str, license_token: str) -> None:
    """Tuma onboarding email; no-op ikiwa env za SMTP hazijajazwa."""
    host = os.getenv("SMTP_HOST")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER")
    pwd = os.getenv("SMTP_PASS")
    sender = os.getenv("SMTP_FROM", "MesejiMasta <no-reply@mesejimasta.com>")

    if not (host and user and pwd):
        return  # dev no-op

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
