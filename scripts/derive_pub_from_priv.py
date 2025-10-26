import os, base64
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

def b64u_decode(s: str) -> bytes:
    s = s.strip(); s += "=" * ((4 - (len(s) % 4)) % 4)
    return base64.urlsafe_b64decode(s.encode())

def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

pk_b64 = os.environ["PRIVATE_KEY_B64"]
priv = Ed25519PrivateKey.from_private_bytes(b64u_decode(pk_b64))
pub_raw = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
print(b64u(pub_raw))
