from __future__ import annotations

import base64
import hashlib
import hmac
import os
import smtplib
from email.message import EmailMessage

import boto3
from werkzeug.security import check_password_hash, generate_password_hash

SECRET = os.getenv("LICENSE_SIGNING_SECRET", "dev-secret")

# R2 / CDN config
R2_ENDPOINT = os.getenv("R2_ENDPOINT")
R2_REGION = os.getenv("R2_REGION", "auto")
R2_KEY = os.getenv("R2_ACCESS_KEY_ID")
R2_SECRET = os.getenv("R2_SECRET_ACCESS_KEY")
R2_BUCKET = os.getenv("R2_BUCKET", "mesejimasta")
CDN_BASE = os.getenv("R2_PUBLIC_BASEURL", "https://cdn.mesejimasta.com")


def make_password_hash(raw: str) -> str:
    return generate_password_hash(raw)


def verify_password_hash(raw: str, hashed: str) -> bool:
    return check_password_hash(hashed, raw)


def sign_license(payload: str) -> str:
    sig = hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(payload.encode() + b"." + sig).decode()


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
        aws_access_key_id=R2_KEY,
        aws_secret_access_key=R2_SECRET,
        region_name=R2_REGION,
    )


def presign_installer(platform: str, expires: int = 3600) -> str:
    """Return a presigned download URL if R2 creds exist, otherwise CDN fallback."""
    if not (R2_ENDPOINT and R2_KEY and R2_SECRET):
        filename = {
            "windows": "MesejiMasta-Setup.exe",
            "mac": "MesejiMasta-Installer.dmg",
            "linux": "MesejiMasta.AppImage",
        }.get(platform, "MesejiMasta-Setup.exe")
        return f"{CDN_BASE}/downloads/{filename}"

    s3 = _s3_client()
    key = {
        "windows": "downloads/MesejiMasta-Setup.exe",
        "mac": "downloads/MesejiMasta-Installer.dmg",
        "linux": "downloads/MesejiMasta.AppImage",
    }.get(platform, "downloads/MesejiMasta-Setup.exe")

    return s3.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": R2_BUCKET,
            "Key": key,
            "ResponseContentDisposition": "attachment",
        },
        ExpiresIn=expires,
    )


def send_onboarding_email(to_email: str, license_token: str) -> None:
    """Send a simple onboarding email; no-op if SMTP envs are missing."""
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
