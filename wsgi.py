# mesejimasta_site/webhook/wsgi.py
from __future__ import annotations

import sys
from pathlib import Path

# Ongeza repo root kwenye sys.path (Render + local)
ROOT = Path(__file__).resolve().parents[2]  # .../mesejimasta_app
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server import create_app

app = create_app()
application = app
__all__ = ["application", "app"]
