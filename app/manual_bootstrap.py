from __future__ import annotations

from app.db.base import Base
from app.db.session import engine
from app.models.sender_profile import SenderProfile  # noqa: F401

# Muhimu: hizi imports zihakikishe models zinasajiliwa kwenye Base.metadata
from app.models.tenant import Tenant  # noqa: F401


def main() -> None:
    # Hii ita-create *tables zote ambazo hazipo* kulingana na models,
    # na ita-skip tables ambazo tayari zipo (checkfirst=True).
    Base.metadata.create_all(bind=engine)
    print("✅ Created missing tables (if any).")


if __name__ == "__main__":
    main()
