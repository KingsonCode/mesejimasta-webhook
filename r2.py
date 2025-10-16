# mesejimasta_site/webhook/r2.py
from __future__ import annotations

import io
import os

from boto3.session import Session

# boto3 ni optional kwenye baadhi ya envs (tests/dev)
try:
    import boto3  # type: ignore
    from botocore.config import Config  # type: ignore
except ImportError:  # pragma: no cover
    boto3 = None  # type: ignore[assignment]
    Config = None  # type: ignore[assignment]

# ===== Env =====
R2_ENDPOINT = os.getenv("R2_ENDPOINT")  # e.g. https://<account>.r2.cloudflarestorage.com
R2_REGION = (os.getenv("R2_REGION", "auto") or "auto").strip().lower()
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY")

# Bucket ya uploads (separate na downloads/public ikiwa unataka)
R2_BUCKET_UPLOADS = os.getenv("R2_BUCKET_UPLOADS") or os.getenv("R2_BUCKET") or "mesejimasta"

# Public CDN base (kama unatumia R2 → Cloudflare CDN)
R2_PUBLIC_BASE = os.getenv("R2_PUBLIC_BASE") or os.getenv("R2_PUBLIC_BASEURL") or "https://cdn.mesejimasta.com"

# Toggle: on/off ResponseContentDisposition wakati wa presign GET (baadhi ya setups hupiga 400)
DISABLE_RESP_DISP = os.getenv("DISABLE_RESP_DISP", "").lower() in {"1", "true", "yes"}


def _endpoint_url(val: str | None) -> str | None:
    if not val:
        return None
    v = val.strip()
    if v.startswith(("http://", "https://")):
        return v
    return f"https://{v}"


def _client():
    """Return s3 client configured for R2 or None if boto3 isn't available."""
    if not (boto3 and Config):
        return None
    if not (R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY and R2_ENDPOINT and R2_BUCKET_UPLOADS):
        return None
    sess = Session()
    return sess.client(
        "s3",
        endpoint_url=_endpoint_url(R2_ENDPOINT),
        aws_access_key_id=R2_ACCESS_KEY_ID,
        aws_secret_access_key=R2_SECRET_ACCESS_KEY,
        region_name=R2_REGION,  # "auto"
        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
    )


def public_url(key: str) -> str:
    """
    Geuza key -> public CDN URL. Hii haihitaji boto3.
    Mfano: key="uploads/2025/10/file.pdf" → https://cdn.../uploads/2025/10/file.pdf
    """
    key = key.lstrip("/")
    return f"{R2_PUBLIC_BASE}/{key}"


def upload_bytes(key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
    """
    PANDISHA bytes moja kwa moja. Inarudisha key.
    Ikiwa boto3/env hazipo, itainua ValueError ili uamue fallback (mf. local storage).
    """
    s3 = _client()
    if not s3:
        raise ValueError("R2 client not configured (check boto3 and R2_* envs)")
    s3.put_object(Bucket=R2_BUCKET_UPLOADS, Key=key, Body=data, ContentType=content_type)
    return key


def upload_fileobj(
    key: str,
    fileobj: io.BufferedReader | io.BytesIO,
    content_type: str = "application/octet-stream",
) -> str:
    s3 = _client()
    if not s3:
        raise ValueError("R2 client not configured (check boto3 and R2_* envs)")
    s3.upload_fileobj(
        Fileobj=fileobj,
        Bucket=R2_BUCKET_UPLOADS,
        Key=key,
        ExtraArgs={"ContentType": content_type},
    )
    return key


def delete_object(key: str) -> None:
    s3 = _client()
    if not s3:
        raise ValueError("R2 client not configured (check boto3 and R2_* envs)")
    s3.delete_object(Bucket=R2_BUCKET_UPLOADS, Key=key)


def presign_get(key: str, expires: int = 3600, as_attachment: bool = True) -> str:
    """
    Presign GET kwa object moja. Kipaumbele: R2 presign → vinginevyo public CDN URL.
    KUMBUKA: usiongeze query params nyingine baada ya kusaini (itavunja SigV4).
    """
    s3 = _client()
    if not s3:
        return public_url(key)

    params = {"Bucket": R2_BUCKET_UPLOADS, "Key": key}
    if as_attachment and not DISABLE_RESP_DISP:
        params["ResponseContentDisposition"] = "attachment"

    return s3.generate_presigned_url(
        "get_object",
        Params=params,
        ExpiresIn=expires,
        HttpMethod="GET",
    )


def presign_put(key: str, expires: int = 3600, content_type: str = "application/octet-stream") -> str:
    """
    Presign PUT kwa direct upload kutoka client (mf. S3 multipart ya baadaye).
    """
    s3 = _client()
    if not s3:
        raise ValueError("R2 client not configured (check boto3 and R2_* envs)")

    return s3.generate_presigned_url(
        "put_object",
        Params={"Bucket": R2_BUCKET_UPLOADS, "Key": key, "ContentType": content_type},
        ExpiresIn=expires,
        HttpMethod="PUT",
    )
