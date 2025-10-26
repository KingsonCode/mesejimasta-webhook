from sqlalchemy import func

from app.db.session import SessionLocal, engine
from app.models.license_device import LicenseDevice

print("SCRIPT engine.url =", str(engine.url))

s = SessionLocal()
print("SCRIPT license_devices count =", s.query(func.count(LicenseDevice.device_id)).scalar() or 0)
