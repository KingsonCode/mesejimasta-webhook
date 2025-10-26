import os, base64
from datetime import datetime, timedelta, timezone
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption
import jwt  # PyJWT

def b64u_decode(s: str) -> bytes:
    s = s.strip(); s += "=" * ((4 - (len(s) % 4)) % 4)
    return base64.urlsafe_b64decode(s.encode())

pk_b64 = os.environ.get("PRIVATE_KEY_B64") or ""
if not pk_b64:
    raise SystemExit("Set PRIVATE_KEY_B64 env (base64url of 32-byte Ed25519 private key)")
key = Ed25519PrivateKey.from_private_bytes(b64u_decode(pk_b64))

now = datetime.now(timezone.utc)
payload = {
    "aud": os.getenv("MM_AUD", "mesejimasta-webhook"),
    "iss": os.getenv("MM_ISS", "mesejimasta-prod"),
    "sub": os.getenv("MM_SUB", "dev-user"),
    "device_id": os.getenv("MM_DEVICE_ID", "TEST-PC-02"),
    "plan": os.getenv("MM_PLAN", "ProElite"),
    "iat": int(now.timestamp()),
    "exp": int((now + timedelta(days=14)).timestamp()),
}
token = jwt.encode(payload, key, algorithm="EdDSA", headers={"kid":"ms-v1"})
print(token)
