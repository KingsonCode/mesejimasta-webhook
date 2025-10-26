from datetime import datetime

from app.db.session import SessionLocal
from app.models.license import License

tok = r"""eyJhbGciOiJFZERTQSIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwicGxhbiI6IlNvbG8iLCJxdW90YSI6MzAwMCwibWF4X2RldmljZXMiOjEsInByaWNlX3R6cyI6OTkwMDAsImRldmljZV9pZCI6IkRFVi1QQy0wMSIsInBlcmlvZCI6IjIwMjUtMTAifQ.fJKgsDnF4-HxMpSi-OfLFv0KHu1TbcDp-FjMM8HL1oxj1xhqQpn0PzIVxpHvj2dBoBe_yAUTiR3MD7dgkhBdBg"""

s = SessionLocal()
lic = s.query(License).filter(License.token == tok).first()
if not lic:
    lic = License(
        token=tok,
        user_id=1,
        plan="Solo",
        quota_remaining=3000,
        created_at=datetime.utcnow(),
    )
    s.add(lic)
    s.commit()
print("License row ready: id=", lic.id if lic else None)
