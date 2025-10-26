import base64
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption, PublicFormat

def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

priv = Ed25519PrivateKey.generate()
priv_raw = priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
pub_raw  = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)

print("PRIVATE_KEY_B64=", b64u(priv_raw))
print("PUBLIC_KEY_B64 =", b64u(pub_raw))
print("LEN(priv)=", len(priv_raw), "LEN(pub)=", len(pub_raw))
