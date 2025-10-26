# mesejimasta_site/webhook/app/scripts/seed_license.py
from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from app.core.config import PLAN_META, normalize_plan
from app.db.session import SessionLocal
from app.models.license import License

# ---- Configurable via env ----
TOKEN = os.getenv("MM_TEST_TOKEN", "ELITE_TEST_TOKEN")
INPUT_PLAN = os.getenv("MM_TEST_PLAN", "Elite")  # Solo/Biz/Elite or ProSolo/ProBiz/ProElite
USER_ID = int(os.getenv("MM_TEST_USER_ID", "0"))  # system/test user id

# ---- Aliases -> canonical ----
SYN = {
    "Solo": "ProSolo",
    "Biz": "ProBiz",
    "Elite": "ProElite",
    "PROELITE": "ProElite",
}

# ---- Safe defaults if PLAN_META misses keys ----
DEFAULTS = {
    "Trial": {"quota_total": 100, "max_devices": 1, "branding_required": True},
    "ProSolo": {"quota_total": 10_000, "max_devices": 1, "branding_required": False},
    "ProBiz": {"quota_total": 50_000, "max_devices": 3, "branding_required": False},
    "ProElite": {"quota_total": 120_000, "max_devices": 5, "branding_required": False},
    "Enterprise": {"quota_total": 0, "max_devices": 50, "branding_required": False},  # 0 = flexible
}


def resolve_plan(p: str) -> str:
    p2 = SYN.get(p, p)
    try:
        return normalize_plan(p2)
    except (KeyError, AttributeError, ValueError):
        return p2


def pick_quota(meta: dict, plan: str) -> int:
    for k in ("quota", "quota_total", "limit"):
        v = meta.get(k)
        if isinstance(v, int):
            return int(v)
    if plan in DEFAULTS:
        return DEFAULTS[plan]["quota_total"]
    raise KeyError(f"PLAN_META for '{plan}' has no quota-like keys (quota/quota_total/limit). META={meta}")


def pick_max_devices(meta: dict, plan: str) -> int:
    for k in ("max_devices", "devices"):
        v = meta.get(k)
        if isinstance(v, int):
            return int(v)
    if plan in DEFAULTS:
        return DEFAULTS[plan]["max_devices"]
    return 1


def pick_branding(meta: dict, plan: str) -> bool:
    if "branding_required" in meta:
        return bool(meta["branding_required"])
    if plan in DEFAULTS:
        return DEFAULTS[plan]["branding_required"]
    return False


def main() -> None:
    plan = resolve_plan(INPUT_PLAN)
    if plan not in PLAN_META and plan not in DEFAULTS:
        raise KeyError(f"Unknown plan '{INPUT_PLAN}' → resolved '{plan}'. Valid: {list(PLAN_META.keys())} + DEFAULTS")
    meta = PLAN_META.get(plan, {})
    quota_total = pick_quota(meta, plan)
    max_devices = pick_max_devices(meta, plan)
    branding_required = pick_branding(meta, plan)

    with SessionLocal() as db:
        lic = db.query(License).filter(License.token == TOKEN).one_or_none()
        if not lic:
            lic = License(token=TOKEN, plan=plan)
            db.add(lic)

        # required fields
        lic.user_id = USER_ID
        lic.plan = plan
        lic.quota_total = quota_total
        lic.quota_used = 0

        # optional fields (silence type-checker via Any)
        lic_any = cast(Any, lic)
        if hasattr(lic, "max_devices"):
            lic_any.max_devices = max_devices
        if hasattr(lic, "branding_required"):
            lic_any.branding_required = branding_required
        if hasattr(lic, "expires_at"):
            lic_any.expires_at = datetime.now(UTC) + timedelta(days=365)

        db.commit()
        print(
            f"Seeded license {TOKEN} user_id={USER_ID} plan={plan} "
            f"quota_total={lic.quota_total} "
            f"{'max_devices=' + str(getattr(lic, 'max_devices', 'n/a'))} "
            f"{'branding_required=' + str(getattr(lic, 'branding_required', 'n/a'))}"
        )


if __name__ == "__main__":
    main()
