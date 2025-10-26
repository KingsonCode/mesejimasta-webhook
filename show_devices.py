from app.db.session import SessionLocal
from app.models.license_device import LicenseDevice

s = SessionLocal()
rows = s.query(LicenseDevice).order_by(LicenseDevice.id).all()
print("license_devices:")
for r in rows:
    print(dict(id=r.id, user_id=r.user_id, device_id=r.device_id, plan=r.plan))
