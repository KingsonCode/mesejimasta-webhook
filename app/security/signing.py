from __future__ import annotations

import base64
import json
import os
from typing import Any

from nacl.signing import SigningKey


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64u_decode(s: str) -> bytes:
    pad = "=" * ((4 - (len(s) % 4)) % 4)
    return base64.urlsafe_b64decode(s + pad)


def sign_license(claims: dict[str, Any], private_key_b64: str | None = None) -> str:
    key_b64 = (private_key_b64 or os.getenv("LICENSE_PRIVATE_KEY_B64") or "").strip()
    if not key_b64:
        raise RuntimeError("Missing LICENSE_PRIVATE_KEY_B64 for signing")
    seed = _b64u_decode(key_b64)
    if len(seed) != 32:
        raise RuntimeError("Ed25519 private key seed must be 32 bytes (base64url-encoded)")

    sk = SigningKey(seed)
    header = {"alg": "EdDSA", "typ": "JWT"}
    h = _b64u(json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    p = _b64u(json.dumps(claims, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    sig = sk.sign(f"{h}.{p}".encode("ascii")).signature
    s = _b64u(sig)
    return f"{h}.{p}.{s}"
