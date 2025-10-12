# webhook/seed_user.py
import os

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from .models import User
from .utils import make_password_hash

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise SystemExit("Set DATABASE_URL")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def upsert_user(email: str, password: str, full_name: str = ""):
    with Session() as s:
        user = s.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if user is None:
            user = User(email=email, full_name=full_name or "")
            s.add(user)
            s.flush()
        user.password_hash = make_password_hash(password)
        s.commit()
        print("Seeded:", email)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Usage: python seed_user.py <email> <password> [full_name]")
        raise SystemExit(1)
    email = sys.argv[1]
    password = sys.argv[2]
    full_name = sys.argv[3] if len(sys.argv) > 3 else ""
    upsert_user(email, password, full_name)
