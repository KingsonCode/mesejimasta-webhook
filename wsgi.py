# mesejimasta_site/webhook/wsgi.py
from __future__ import annotations

import sys
from contextlib import suppress
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # .../mesejimasta_app
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server import create_app  # ✅ sasa Pylance anaiona

app = create_app()

with suppress(ImportError, AttributeError):
    from server.routes.lic_pubkey import bp as lic_pubkey_bp  # type: ignore[attr-defined]

    app.register_blueprint(lic_pubkey_bp)

application = app
__all__ = ["application", "app"]
