# app/utils/time.py
from __future__ import annotations

from datetime import UTC, datetime


def this_period() -> str:
    now = datetime.now(UTC)
    return f"{now.year:04d}-{now.month:02d}"
