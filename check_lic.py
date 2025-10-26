import os

from app.services.license import get_license_by_key

tok = os.environ["MM_TOKEN"]
lic = get_license_by_key(tok)
print(
    "license:",
    None if not lic else dict(id=lic.id, user_id=lic.user_id, plan=lic.plan, quota_remaining=lic.quota_remaining),
)
