# mesejimasta_site/webhook/wsgi.py
from __future__ import annotations

import sys
from contextlib import suppress  # ✅
from pathlib import Path

# Ongeza path ya mzizi wa repo ili tuweze `from server import create_app`
ROOT = Path(__file__).resolve().parents[2]  # .../mesejimasta_app
sys.path.insert(0, str(ROOT))

from server import create_app  # comes from /wsgi.py’s pattern

app = create_app()

# (hiari) sajili blueprint ya /lic/pubkey bila blind except
with suppress(ImportError, AttributeError):  # ✅ hakuna BLE001
    from server.routes.lic_pubkey import bp as lic_pubkey_bp  # type: ignore[attr-defined]

    app.register_blueprint(lic_pubkey_bp)

application = app
__all__ = ["application", "app"]
