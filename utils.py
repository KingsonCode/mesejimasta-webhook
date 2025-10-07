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


# ====== Downloads presign (GET + HEAD) ======
def presign_installer(platform: str, *, get_expires: int = 3600, head_expires: int = 300) -> dict[str, str | None]:
    """
    Rejesha presigned URLs kwa GET na HEAD ili smoke tests zifanye kazi bila kupakua faili lote.
    Ikiwa R2 haijaconfigure, tunarudisha CDN fallback kwa GET tu (HEAD itakuwa None).

    Returns: {"get": <url>, "head": <url_or_None>}
    """
    # Canonical mapping ya majina ya faili
    key_map = {
        "windows": "downloads/MesejiMasta-Setup.exe",
        "macos": "downloads/MesejiMasta-mac.dmg",  # macOS ni .dmg
        "linux": "downloads/mesejimasta-linux.AppImage",
    }
    # Fallback filenames kwa CDN (zinapatana na key_map)
    cdn_file = {
        "windows": "MesejiMasta-Setup.exe",
        "macos": "MesejiMasta-mac.dmg",
        "linux": "mesejimasta-linux.AppImage",
    }

    if platform not in key_map:
        raise ValueError(f"unsupported platform: {platform}")

    # Kama R2 creds hazipo, rudi CDN public URL
    if not (R2_ENDPOINT and R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY and R2_BUCKET):
        filename = cdn_file[platform]
        return {
            "get": f"{CDN_BASE}/downloads/{filename}",
            "head": None,
        }

    s3 = _s3_client()
    key = key_map[platform]

    get_url = s3.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": R2_BUCKET,
            "Key": key,
            "ResponseContentDisposition": "attachment",
        },
        ExpiresIn=get_expires,
        HttpMethod="GET",
    )

    head_url = s3.generate_presigned_url(
        "head_object",
        Params={"Bucket": R2_BUCKET, "Key": key},
        ExpiresIn=head_expires,
        HttpMethod="HEAD",
    )

    return {"get": get_url, "head": head_url}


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
