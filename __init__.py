# mesejimasta_site/webhook/__init__.py
from __future__ import annotations

"""
Webhook package.

IMPORTANT:
- Avoid heavy imports at package import-time (pytest will import packages in ways
  that easily trigger circular imports).
- Legacy shims are kept, but guarded to avoid side-effects during tests.
"""

__all__ = []

import os as _os
import sys as _sys


def _running_tests() -> bool:
    return (
        "PYTEST_CURRENT_TEST" in _os.environ
        or "pytest" in _sys.modules
        or _os.getenv("RUNNING_TESTS", "").lower() in ("1", "true", "yes", "on")
    )


# --- Legacy absolute-import shims (best-effort) ---
# NOTE: Skip during tests to avoid circular import chains.
if not _running_tests():
    _IMPORT_EXC = (ImportError, ModuleNotFoundError, AttributeError, RuntimeError)

    try:
        from . import utils as _utils  # noqa: F401
    except _IMPORT_EXC:
        _utils = None  # type: ignore[assignment]
    else:
        _sys.modules.setdefault("utils", _utils)

    try:
        from . import internal as _internal  # noqa: F401
    except _IMPORT_EXC:
        _internal = None  # type: ignore[assignment]
    else:
        _sys.modules.setdefault("internal", _internal)

    try:
        from . import ratelimit as _ratelimit  # noqa: F401
    except _IMPORT_EXC:
        _ratelimit = None  # type: ignore[assignment]
    else:
        _sys.modules.setdefault("ratelimit", _ratelimit)
