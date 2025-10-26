# app/models/__init__.py
"""
Central model registry so that `import app.models` populates Base.metadata
for Alembic autogenerate and runtime reflection.
"""

from __future__ import annotations

from importlib.util import find_spec

# Always-present models
from .license import License  # noqa: F401


def _maybe_import(module_path: str, import_stmt: str) -> None:
    """
    Import a model module only if it exists, without raising on missing files.
    Avoids blind `except Exception` and keeps linters happy.
    """
    if find_spec(module_path) is not None:
        exec(import_stmt, globals(), globals())


# Optional models (import only if the file exists)
_maybe_import("app.models.license_device", "from .license_device import LicenseDevice  # noqa: F401")
_maybe_import("app.models.send_log", "from .send_log import SendLog  # noqa: F401")

# Export only the symbol(s) that are guaranteed to exist statically
__all__ = ["License"]
