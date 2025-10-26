from __future__ import annotations

# Canonical plan names
VALID_PLANS: tuple[str, ...] = ("Trial", "ProSolo", "ProBiz", "ProElite")

# Quotas (msgs) — UPDATED: ProElite 200k -> 120k
PLAN_QUOTAS: dict[str, int] = {
    "Trial": 100,
    "ProSolo": 10_000,
    "ProBiz": 50_000,
    "ProElite": 120_000,
}
# Back-compat alias kwa code ya zamani
PLAN_CREDITS: dict[str, int] = PLAN_QUOTAS

# Prices (TZS) — UPDATED: ProElite 499,000
PLAN_PRICES_TZS: dict[str, int] = {
    "ProSolo": 99_000,
    "ProBiz": 199_000,
    "ProElite": 499_000,
}

# Device limits (optional)
PLAN_DEVICE_LIMITS: dict[str, int | None] = {
    "Trial": 1,
    "ProSolo": 1,
    "ProBiz": 3,
    "ProElite": 5,
}

# Aliases (UI/legacy → canonical)
_PLAN_ALIASES: dict[str, str] = {
    # trial
    "trial": "Trial",
    "free": "Trial",
    "test": "Trial",
    # solo → ProSolo
    "solo": "ProSolo",
    "starter": "ProSolo",
    "basic": "ProSolo",
    "prosolo": "ProSolo",
    "pro solo": "ProSolo",
    # biz → ProBiz
    "biz": "ProBiz",
    "business": "ProBiz",
    "probiz": "ProBiz",
    "pro biz": "ProBiz",
    # elite → ProElite
    "elite": "ProElite",
    "proelite": "ProElite",
    "pro elite": "ProElite",
    # old marketing short names (map to canonical)
    "trial ": "Trial",
}

# Aggregated metadata (useful for UI/receipts)
PLAN_META: dict[str, dict[str, int | str | None]] = {
    name: {
        "name": name,
        "quota": PLAN_QUOTAS.get(name, 0),
        "price_tzs": PLAN_PRICES_TZS.get(name),
        "device_limit": PLAN_DEVICE_LIMITS.get(name),
    }
    for name in VALID_PLANS
}


def normalize_plan(name: str) -> str:
    if not isinstance(name, str):
        return str(name)
    n = name.strip().lower()
    # ondoka spaces ndogo
    n_compact = n.replace(" ", "")
    return _PLAN_ALIASES.get(n) or _PLAN_ALIASES.get(n_compact) or name.strip()
