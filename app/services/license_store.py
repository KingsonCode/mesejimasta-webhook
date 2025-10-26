# app/services/license_store.py
from __future__ import annotations

from typing import TYPE_CHECKING, Any  # noqa: F401

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.core.config import (
    PLAN_CREDITS as _PLAN_CREDITS,
    PLAN_QUOTAS as _PLAN_QUOTAS,
    normalize_plan,
)
from app.db.session import SessionLocal
from app.models.license import License

# ----- Optional import ya LicenseDevice (ikikosekana, tuna-skip binding) -----
# Kwa Pylance: toa hint ya wakati wa type-checking tu.
if TYPE_CHECKING:  # hiki hakikimbi wakati wa runtime
    from app.models.license_device import LicenseDevice as _LicenseDevice  # noqa: F401

try:
    # Runtime import (ikifanikia tunaitumia; ikikosekana tunaendelea bila device-binding)
    from app.models.license_device import LicenseDevice as _LD  # type: ignore
except (ModuleNotFoundError, ImportError):
    _LD = None  # type: ignore[assignment]

# Aina salama kwa Pylance/runtime: inaweza kuwa class au None
LicenseDeviceModel = _LD  # type: Any


def _get_quota(plan: str) -> int:
    """Pata quota kwa mpango; QUOTAS mpya kisha fallback CREDITS (back-compat)."""
    if plan in _PLAN_QUOTAS:
        return int(_PLAN_QUOTAS[plan])
    return int(_PLAN_CREDITS.get(plan, 0))


def set_plan_and_credits(lic: License, plan_raw: str) -> License:
    """
    Normalize plan, weka lic.plan na quota ya mwanzo bila kugusa `quota_used`.
    - Ikiwa model ina `quota_total`: weka hapo (schema mpya).
    - Vinginevyo, kama bado una `quota_remaining`: weka hapo (legacy schema).
    """
    plan = normalize_plan(plan_raw)
    lic.plan = plan  # type: ignore[assignment]
    quota = _get_quota(plan)

    if hasattr(lic, "quota_total"):
        # Pylance anaweza kulia ikiwa stub haijaupdatiwa — tutatumia setattr.
        lic.quota_total = quota  # type: ignore[attr-defined]
    elif hasattr(lic, "quota_remaining"):
        lic.quota_remaining = quota  # type: ignore[attr-defined]
    else:
        # Kama hakuna field yoyote, acha tu (better than breaking)
        pass

    return lic


def add_bound_device(
    license_token: str,
    machine_id: str,
    device_limit: int | None,
    plan: str,
) -> bool:
    """
    Bind device kwa mtumiaji (user_id) wa license husika:

    - Pata user_id kupitia license_token.
    - KAMA device hii tayari ipo kwa user huyo, huisha plan (na rudi True) bila kugonga limit.
    - Vinginevyo, heshimu device_limit kabla ya INSERT mpya.
    - UPSERT kwa (user_id, device_id): INSERT; ukipatwa na IntegrityError → UPDATE plan.

    Kumbuka: Kama `LicenseDevice` model haipo (au haijapatikana), tutarudisha True
    ili activation isi-break — lakini hutakuwa na enforcement ya device-limit.
    """
    # Lazy import ili kuepuka circular import
    from app.services.license import get_license_by_key

    lic = get_license_by_key(license_token)
    if not lic or getattr(lic, "user_id", None) is None:
        return False

    try:
        user_id = int(lic.user_id)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False

    # Kama hatuna LicenseDevice model, skip enforcement (but don't break UX)
    if LicenseDeviceModel is None:
        return True

    with SessionLocal() as db:
        # 0) Je, device hii tayari ipo kwa user huyu?
        existing = (
            db.query(LicenseDeviceModel)
            .filter(LicenseDeviceModel.user_id == user_id, LicenseDeviceModel.device_id == machine_id)
            .first()
        )
        if existing:
            # Ruhusu re-activation ya device ile ile bila kugonga limit
            if getattr(existing, "plan", None) != plan:
                (
                    db.query(LicenseDeviceModel)
                    .filter(LicenseDeviceModel.user_id == user_id, LicenseDeviceModel.device_id == machine_id)
                    .update({LicenseDeviceModel.plan: plan}, synchronize_session=False)
                )
                db.commit()
            return True

        # 1) Heshimu limit KABLA ya kujaribu INSERT mpya
        if device_limit is not None:
            current = (
                db.query(func.count(LicenseDeviceModel.device_id))
                .filter(LicenseDeviceModel.user_id == user_id)
                .scalar()
            ) or 0
            if int(current) >= int(device_limit):
                return False

        # 2) INSERT mpya (kama hakuna conflict). Ikiwa conflict, UPDATE plan
        obj = LicenseDeviceModel(user_id=user_id, device_id=machine_id, plan=plan)
        db.add(obj)
        try:
            db.commit()
            return True
        except IntegrityError:
            db.rollback()
            (
                db.query(LicenseDeviceModel)
                .filter(LicenseDeviceModel.user_id == user_id, LicenseDeviceModel.device_id == machine_id)
                .update({LicenseDeviceModel.plan: plan}, synchronize_session=False)
            )
            db.commit()
            return True


__all__ = ["add_bound_device", "set_plan_and_credits"]
