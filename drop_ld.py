from sqlalchemy import text

from app.db.session import engine

with engine.begin() as conn:
    conn.execute(text("DROP TABLE IF EXISTS license_devices CASCADE;"))
print("Dropped license_devices")
