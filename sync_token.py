from app.db.session import SessionLocal
from app.models.license import License

tok = r"""eyJhbGciOiJFZERTQSIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwicGxhbiI6IlNvbG8iLCJxdW90YSI6MzAwMCwibWF4X2RldmljZXMiOjEsInByaWNlX3R6cyI6OTkwMDAsImRldmljZV9pZCI6IkRFVi1QQy0wMSIsInBlcmlvZCI6IjIwMjUtMTAifQ.fJKgsDnF4-HxMpSi-OfLFv0KHu1TbcDp-FjMM8HL1oxj1xhqQpn0PzIVxpHvj2dBoBe_yAUTiR3MD7dgkhBdBg"""
s = SessionLocal()
lic = s.query(License).order_by(License.id).first()
if lic is None:
    print("No License row found. Seed first.")
else:
    lic.token = tok
    s.commit()
    print(
        r"Updated license.token to match your \eyJhbGciOiJFZERTQSIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwicGxhbiI6IlNvbG8iLCJxdW90YSI6MzAwMCwibWF4X2RldmljZXMiOjEsInByaWNlX3R6cyI6OTkwMDAsImRldmljZV9pZCI6IkRFVi1QQy0wMSIsInBlcmlvZCI6IjIwMjUtMTAifQ.fJKgsDnF4-HxMpSi-OfLFv0KHu1TbcDp-FjMM8HL1oxj1xhqQpn0PzIVxpHvj2dBoBe_yAUTiR3MD7dgkhBdBg."
    )
