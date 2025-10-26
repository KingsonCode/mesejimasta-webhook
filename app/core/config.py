# app/core/config.py
from __future__ import annotations

import os
from typing import Any


# -------------------------
# Helpers za kusoma ENV
# -------------------------
def _get_env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return str(val).strip().lower() in {"1", "true", "yes", "y", "on"}


def _get_env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _csv(name: str, default: str = "") -> list[str]:
    raw = os.getenv(name, default).strip()
    if not raw:
        return []
    return [x.strip() for x in raw.split(",") if x.strip()]


# -------------------------
# Settings kuu za App
# -------------------------
class Settings:
    # --- Runtime ---
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = _get_env_int("PORT", 8001)
    RELOAD: bool = _get_env_bool("RELOAD", False)
    WORKERS: int = _get_env_int("WORKERS", 1)
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "info")
    UVICORN_ACCESS_LOG: bool = _get_env_bool("UVICORN_ACCESS_LOG", True)
    TZ: str = os.getenv("TZ", "Africa/Dar_es_Salaam")

    # --- Safety / Feature flags ---
    MM_DEBUG: bool = _get_env_bool("MM_DEBUG", False)
    MM_BOOTSTRAP_DB: bool = _get_env_bool("MM_BOOTSTRAP_DB", False)
    MM_LICENSE_BYPASS: bool = _get_env_bool("MM_LICENSE_BYPASS", False)
    MM_TRIAL_BYPASS: bool = _get_env_bool("MM_TRIAL_BYPASS", False)

    # --- CORS ---
    CORS_ALLOW_ORIGINS: list[str] = _csv("CORS_ALLOW_ORIGINS", "https://app.mesejimasta.com")
    CORS_ALLOW_CREDENTIALS: bool = _get_env_bool("CORS_ALLOW_CREDENTIALS", True)
    CORS_ALLOW_METHODS: list[str] = _csv("CORS_ALLOW_METHODS", "*")
    CORS_ALLOW_HEADERS: list[str] = _csv("CORS_ALLOW_HEADERS", "*")

    # --- License ---
    LICENSE_PUBLIC_KEY_B64: str = os.getenv("LICENSE_PUBLIC_KEY_B64", "")
    LICENSE_PUBLIC_KEY_FILE: str = os.getenv("LICENSE_PUBLIC_KEY_FILE", "")
    LICENSE_EXPECT_AUD: str = os.getenv("LICENSE_EXPECT_AUD", "mesejimasta-webhook")
    LICENSE_EXPECT_ISS: str = os.getenv("LICENSE_EXPECT_ISS", "mesejimasta-prod")
    LICENSE_CLOCK_SKEW_S: int = _get_env_int("LICENSE_CLOCK_SKEW_S", 60)

    # --- Body / limits ---
    MAX_JSON_BODY: int = _get_env_int("MAX_JSON_BODY", 1_048_576)

    # --- Observability ---
    SENTRY_DSN: str = os.getenv("SENTRY_DSN", "")
    SENTRY_ENV: str = os.getenv("SENTRY_ENV", "production")
    OTEL_EXPORTER_OTLP_ENDPOINT: str = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    OTEL_SERVICE_NAME: str = os.getenv("OTEL_SERVICE_NAME", "mesejimasta-webhook")

    # --- Proxy/TLS awareness ---
    TRUST_X_FORWARDED: bool = _get_env_bool("TRUST_X_FORWARDED", True)
    FORCE_HTTPS: bool = _get_env_bool("FORCE_HTTPS", False)

    # --- Database ---
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")
    DB_POOL_SIZE: int = _get_env_int("DB_POOL_SIZE", 5)
    DB_MAX_OVERFLOW: int = _get_env_int("DB_MAX_OVERFLOW", 10)
    DB_POOL_RECYCLE: int = _get_env_int("DB_POOL_RECYCLE", 1800)
    DB_POOL_PRE_PING: bool = _get_env_bool("DB_POOL_PRE_PING", True)

    # --- PRICING / QUOTAS ---
    PLAN_META: dict[str, dict[str, Any]] = {
        "Trial": {
            "price_tzs": 0,
            "monthly_quota": 100,
            "branding_required": True,  # Trial lazima "Powered by …"
            "overage": "block",  # block|allow|allow_with_fee
            # "device_limit": 1,         # (optional) set explicitly if you want
        },
        "ProSolo": {
            "price_tzs": 99_000,
            "monthly_quota": 10_000,
            "branding_required": False,
            "overage": "block",
            # "device_limit": 1,
        },
        "ProBiz": {
            "price_tzs": 199_999,
            "monthly_quota": 50_000,
            "branding_required": False,
            "overage": "block",
            # "device_limit": 3,
        },
        "ProElite": {
            "price_tzs": 299_000,
            "monthly_quota": 120_000,
            "branding_required": False,
            "overage": "block",
            # "device_limit": 5,
        },
        "BizMax": {
            "price_tzs": 499_000,
            "monthly_quota": 120_000,
            "branding_required": False,
            "overage": "block",
            # "device_limit": 10,
        },
    }


settings = Settings()


# -------------------------
# Helpers za mipango (plans)
# -------------------------
PLAN_META: dict[str, dict[str, Any]] = settings.PLAN_META
VALID_PLANS: set[str] = set(PLAN_META.keys())

# Back-compat maps (useful kwa UI/analytics)
PLAN_PRICES_TZS: dict[str, int] = {k: int(v.get("price_tzs", 0)) for k, v in PLAN_META.items()}
PLAN_QUOTAS: dict[str, int] = {k: int(v.get("monthly_quota", 0)) for k, v in PLAN_META.items()}

# 🔁 Back-compat for older modules (e.g., license_store)
# Historically, "credits" == "monthly_quota"
PLAN_CREDITS: dict[str, int] = dict(PLAN_QUOTAS)

# Device limits default to 1 unless set explicitly in PLAN_META["device_limit"]
PLAN_DEVICE_LIMITS: dict[str, int] = {k: int(v.get("device_limit", 1)) for k, v in PLAN_META.items()}


def normalize_plan(raw: str) -> str:
    """Kubali majina ya mpango (case-insensitive) na urudishe canonical key."""
    p = (raw or "").strip()
    for k in VALID_PLANS:
        if k.lower() == p.lower():
            return k
    raise ValueError("Unknown plan")


def plan_quota(plan: str) -> int:
    """Rejesha monthly_quota ya mpango uliotolewa."""
    meta = PLAN_META[normalize_plan(plan)]
    return int(meta["monthly_quota"])


def plan_branding_required(plan: str) -> bool:
    """Je, mpango unataka branding? (mf. Trial: True)"""
    return bool(PLAN_META[normalize_plan(plan)]["branding_required"])


__all__ = [
    "settings",
    "PLAN_META",
    "VALID_PLANS",
    "PLAN_PRICES_TZS",
    "PLAN_QUOTAS",
    "PLAN_CREDITS",  # ← added
    "PLAN_DEVICE_LIMITS",  # ← added
    "normalize_plan",
    "plan_quota",
    "plan_branding_required",
]
