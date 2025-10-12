# mesejimasta_site/webhook/wsgi.py
from .app import app as application  # noqa: F401

# Back-compat (kama kuna sehemu inategemea 'app')
app = application

__all__ = ["application", "app"]
