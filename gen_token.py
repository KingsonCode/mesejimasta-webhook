import base64
import json
import os
import time

from nacl.encoding import RawEncoder
from nacl.signing import SigningKey

SK = os.environ.get("LICENSE_PRIVATE_KEY_B64")
assert SK, "Set LICENSE_PRIVATE_KEY_B64"

sk = SigningKey(base64.urlsafe_b64decode(SK))

header = {"alg": "EdDSA", "typ": "JWT"}
payload = {
    "sub": "1",
    "plan": "Solo",
    "quota": 3000,
    "max_devices": 1,
    "price_tzs": 99000,
    "device_id": "DEV-PC-01",
    "period": time.strftime("%Y-%m"),
}


def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


h = b64u(json.dumps(header, separators=(",", ":")).encode())
p = b64u(json.dumps(payload, separators=(",", ":")).encode())
signing_input = f"{h}.{p}".encode()
sig = sk.sign(signing_input, encoder=RawEncoder).signature

print(f"{h}.{p}.{b64u(sig)}")
