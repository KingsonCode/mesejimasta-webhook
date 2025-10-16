from __future__ import annotations

import os


class ProviderSendError(Exception):
    """Raised when the downstream provider fails to accept or send a message."""


def _normalize_phone(raw: str) -> str:
    """
    Normalize number to E.164 if normalizer exists; otherwise return trimmed input.
    Avoid blind exceptions; only handle ImportError from optional deps/paths.
    """
    s = (raw or "").strip()
    if not s:
        return s

    # Priority: absolute import, then package-relative; ignore if module isn't present.
    try:
        from mesejimasta_site.webhook.utils import e164_tz as _e164  # type: ignore
    except ImportError:
        try:
            from .utils import e164_tz as _e164  # type: ignore
        except ImportError:
            _e164 = None  # type: ignore[assignment]

    if _e164:
        norm: str | None = _e164(s)
        return norm or s
    return s


def send_message(phone: str, text: str) -> str:
    """
    Send a message through the configured provider.

    Returns:
        str: provider message id

    Raises:
        ProviderSendError: for both retryable/permanent send failures.

    ENV:
        DRY_RUN=1           → Force mock regardless of PROVIDER_MODE.
        PROVIDER_MODE=mock  → Mock provider (default).
        PROVIDER_MODE=real  → Real provider (TODO: plug your SDK).
    """
    if not phone or not text:
        raise ProviderSendError("Missing phone or text.")

    phone_norm = _normalize_phone(phone)

    # Mode selection (no blind excepts here).
    dry_run = os.getenv("DRY_RUN", "").lower() in {"1", "true", "yes"}
    provider_mode = os.getenv("PROVIDER_MODE", "mock").strip().lower()
    if dry_run:
        provider_mode = "mock"

    if provider_mode == "mock":
        # Fake success path for testing.
        return f"mock-{phone_norm}"

    # ===== REAL PROVIDER (SDK stub) =====
    # Example:
    # try:
    #     provider_id = your_sdk.send_message(to=phone_norm, text=text)
    #     return str(provider_id)
    # except your_sdk.RetryableError as e:
    #     raise ProviderSendError(f"retryable: {e}") from e
    # except your_sdk.PermanentError as e:
    #     raise ProviderSendError(f"permanent: {e}") from e

    raise ProviderSendError("Provider not configured: set PROVIDER_MODE=mock or integrate real SDK.")
