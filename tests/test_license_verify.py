from __future__ import annotations

import base64
import json
import time
from typing import Any

import pytest
from nacl.signing import SigningKey

from app.services.license import LicenseError, verify_ms_license

# ---------- Helpers ----------


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def make_token(sk: SigningKey, header: dict[str, Any], payload: dict[str, Any]) -> str:
    h = b64u(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p = b64u(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h}.{p}".encode("ascii")
    sig = sk.sign(signing_input).signature
    s = b64u(sig)
    return f"{h}.{p}.{s}"


@pytest.fixture(scope="module")
def ed25519_keys() -> tuple[SigningKey, str]:
    sk = SigningKey.generate()
    pk = sk.verify_key
    pk_b64 = b64u(bytes(pk))  # 32 bytes, base64url no padding
    return sk, pk_b64


@pytest.fixture()
def sample_payload() -> dict[str, Any]:
    now = int(time.time())
    return {
        "sub": "123",
        "plan": "Trial",
        "quota": 100,
        "max_devices": 1,
        "price_tzs": 0,
        "device_id": "MACHINE-ABC",
        "period": "2025-10",
        "iat": now,
        "exp": now + 3600,
    }


# ---------- Tests ----------


def test_verify_ok(ed25519_keys: tuple[SigningKey, str], sample_payload: dict[str, Any]) -> None:
    sk, pk_b64 = ed25519_keys
    header = {"alg": "EdDSA", "typ": "JWT"}
    token = make_token(sk, header, sample_payload)
    payload = verify_ms_license(token, pk_b64)
    assert payload["sub"] == "123"
    assert payload["plan"] == "Trial"


def test_verify_reject_wrong_alg_even_if_signature_valid(
    ed25519_keys: tuple[SigningKey, str], sample_payload: dict[str, Any]
) -> None:
    """
    Tunabadilisha header.alg kuwa 'HS256' lakini bado tunasaini kwa Ed25519.
    Saini ni sahihi cryptographically, lakini verify inapaswa kukataa kwa sababu alg si EdDSA/Ed25519.
    """
    sk, pk_b64 = ed25519_keys
    header = {"alg": "HS256", "typ": "JWT"}
    token = make_token(sk, header, sample_payload)
    with pytest.raises(LicenseError) as ex:
        verify_ms_license(token, pk_b64)
    assert "Unsupported alg" in str(ex.value)


def test_verify_fails_on_tampered_payload(ed25519_keys: tuple[SigningKey, str], sample_payload: dict[str, Any]) -> None:
    """
    Baada ya kutengeneza token halali, tunabadili payload segment kidogo → signature verify itashindwa.
    """
    sk, pk_b64 = ed25519_keys
    header = {"alg": "EdDSA", "typ": "JWT"}
    token = make_token(sk, header, sample_payload)
    h, p, s = token.split(".")
    # Tamper: badilisha char ya mwisho ili kubaki valid base64url
    p_tampered = p[:-1] + ("A" if p[-1] != "A" else "B")
    tampered_token = f"{h}.{p_tampered}.{s}"
    with pytest.raises(LicenseError) as ex:
        verify_ms_license(tampered_token, pk_b64)
    assert "Signature verification failed" in str(ex.value)


def test_verify_fails_on_invalid_base64_signature(
    ed25519_keys: tuple[SigningKey, str], sample_payload: dict[str, Any]
) -> None:
    sk, pk_b64 = ed25519_keys
    header = {"alg": "EdDSA", "typ": "JWT"}
    token = make_token(sk, header, sample_payload)
    h, p, s = token.split(".")
    # weka char isiyo halali kwa base64url (mf. '*')
    bad_sig = s[:-1] + "*"
    bad_token = f"{h}.{p}.{bad_sig}"
    with pytest.raises(LicenseError) as ex:
        verify_ms_license(bad_token, pk_b64)
    assert "Signature base64 decoding error" in str(ex.value)


def test_verify_fails_when_public_key_not_32_bytes(sample_payload: dict[str, Any]) -> None:
    # Public key fupi (si 32 bytes)
    short_pk_b64 = b64u(b"short")
    # Token dummy (segments 3) — haitathibitishwa kwa kweli
    token = "eyJhbGciIjoiRWREU0EifQ.eyJzdWIiOiIxMjMifQ.c2lnbm90cmVhbGx5dmFsaWQ"
    with pytest.raises(LicenseError) as ex:
        verify_ms_license(token, short_pk_b64)
    assert "Public key must be 32 bytes" in str(ex.value)


def test_verify_fails_on_malformed_segments(ed25519_keys: tuple[SigningKey, str]) -> None:
    _, pk_b64 = ed25519_keys
    with pytest.raises(LicenseError) as ex:
        verify_ms_license("only-two.parts", pk_b64)
    assert "Malformed token" in str(ex.value)
