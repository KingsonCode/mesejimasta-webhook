# mesejimasta_site/webhook/check_lic.py
import os
import sys

from app.services.license import get_license_by_key

# Token: chukua kutoka env MM_TOKEN au kutoka kwa arg ya kwanza
tok = os.getenv("MM_TOKEN") or (sys.argv[1] if len(sys.argv) > 1 else None)
if not tok:
    print("ERROR: Set MM_TOKEN env var or pass the token as the first CLI argument.")
    sys.exit(1)

lic = get_license_by_key(tok)

payload = (
    None
    if not lic
    else {
        "id": getattr(lic, "id", None),
        "user_id": getattr(lic, "user_id", None),
        "plan": getattr(lic, "plan", None),
        "quota_remaining": getattr(lic, "quota_remaining", None),  # avoids Pylance attr error
    }
)

print("license:", payload)
