# app/observability.py
from __future__ import annotations

import logging
from importlib import import_module

from app.core.config import settings

log = logging.getLogger(__name__)


def _maybe_import(module_name: str):
    """Rudisha module au None bila kumwaga stacktrace ikiwa haipo."""
    try:
        return import_module(module_name)
    except Exception:  # ImportError et al.  # noqa: BLE001
        return None


def init_observability() -> None:
    # --- Sentry ---
    if settings.SENTRY_DSN:
        sentry_sdk = _maybe_import("sentry_sdk")
        if sentry_sdk is None:
            log.warning("SENTRY_DSN is set but 'sentry_sdk' is not installed. Add 'sentry-sdk' to requirements.txt.")
        else:
            sentry_sdk.init(  # type: ignore[attr-defined]
                dsn=settings.SENTRY_DSN,
                environment=settings.SENTRY_ENV,
                traces_sample_rate=0.2,  # tune
            )

    # --- OpenTelemetry (optional) ---
    if settings.OTEL_EXPORTER_OTLP_ENDPOINT:
        # Hapa unaweza kuongeza init ya OTel ukitaka, mfano:
        # from opentelemetry import trace
        # from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        # from opentelemetry.sdk.resources import Resource
        # from opentelemetry.sdk.trace import TracerProvider
        # from opentelemetry.sdk.trace.export import BatchSpanProcessor
        # ... lakini tuache minimal kwa sasa:
        if _maybe_import("opentelemetry.sdk") is None:
            log.warning(
                "OTEL_EXPORTER_OTLP_ENDPOINT is set but OpenTelemetry packages are missing. "
                "Add 'opentelemetry-sdk' and 'opentelemetry-exporter-otlp'."
            )
