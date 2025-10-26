import base64

from nacl.signing import SigningKey

sk = SigningKey.generate()
pk = sk.verify_key

print("PRIVATE_B64=" + base64.urlsafe_b64encode(bytes(sk)).decode())
print("PUBLIC_B64=" + base64.urlsafe_b64encode(bytes(pk)).decode())
