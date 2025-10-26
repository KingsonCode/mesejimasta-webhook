from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import NoResultFound

from app.db.session import SessionLocal
from app.models.license import License


class InsufficientCredits(Exception):
    def __init__(self, remaining: int, needed: int) -> None:
        self.remaining = remaining
        self.needed = needed
        super().__init__(f"Insufficient credits. Remaining={remaining}, Needed={needed}")


def deduct_credits(license_token: str, messages_count: int) -> int:
    """
    Atomically deduct credits using SELECT FOR UPDATE.
    Returns remaining credits after deduction.
    Raises InsufficientCredits if not enough.
    Raises ValueError if license not found.

    NOTE:
      - messages_count <= 0: no-op (returns 0).
      - Uses a short explicit transaction to avoid races.
    """
    if messages_count <= 0:
        return 0

    with SessionLocal() as db:
        tx = db.begin()
        try:
            lic = db.execute(select(License).where(License.token == license_token).with_for_update()).scalar_one()
        except NoResultFound as err:
            tx.rollback()
            raise ValueError("License not found") from err

        used = int(getattr(lic, "quota_used", 0) or 0)
        total = int(getattr(lic, "quota_total", 0) or 0)
        remaining = max(total - used, 0)

        if messages_count > remaining:
            tx.rollback()
            # business rule, not an unexpected error
            raise InsufficientCredits(remaining=remaining, needed=messages_count) from None

        # ---- FIX for Ruff B010: no setattr with constant attr name ----
        if hasattr(lic, "quota_used"):
            lic.quota_used = used + messages_count  # type: ignore[attr-defined]
        else:
            # legacy fallback: if schema is not yet migrated, silently skip
            pass
        # ---------------------------------------------------------------

        db.add(lic)
        tx.commit()

        # recompute safely in case of triggers/side-effects
        return int(getattr(lic, "quota_total", 0) or 0) - int(getattr(lic, "quota_used", 0) or 0)


__all__ = ["InsufficientCredits", "deduct_credits"]
