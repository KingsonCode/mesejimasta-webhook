from app.db.session import SessionLocal
from app.models.license import License

tok = r"""eyJhbGciOiJFZERTQSIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwicGxhbiI6IlNvbG8iLCJxdW90YSI6MzAwMCwibWF4X2RldmljZXMiOjEsInByaWNlX3R6cyI6OTkwMDAsImRldmljZV9pZCI6IkRFVi1QQy0wMSIsInBlcmlvZCI6IjIwMjUtMTAifQ.fJKgsDnF4-HxMpSi-OfLFv0KHu1TbcDp-FjMM8HL1oxj1xhqQpn0PzIVxpHvj2dBoBe_yAUTiR3MD7dgkhBdBg"""

s = SessionLocal()
row = s.query(License).order_by(License.id).first()
print("same?", tok == row.token)
print("lens:", len(tok), len(row.token))
print("tok[:32]:", tok[:32])
print("db [:32]:", row.token[:32])
