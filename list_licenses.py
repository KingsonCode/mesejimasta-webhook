from app.db.session import SessionLocal
from app.models.license import License

s = SessionLocal()
rows = s.query(License).order_by(License.id).all()
print("licenses:")
for r in rows:
    t = (r.token or "")[:32] + ("..." if r.token and len(r.token) > 32 else "")
    print(dict(id=r.id, user_id=r.user_id, plan=r.plan, token_preview=t))
