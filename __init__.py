# mesejimasta_site/webhook/__init__.py

# Expose package metadata if you want
__all__ = []

# --- Shim za uoanifu (legacy absolute imports) ---
# Lengo: kama kuna mahali popote (hata lib ya pembeni) inajaribu `import models`,
# ipate module sahihi kutoka kwenye package hii.
import sys as _sys

from . import models as _models  # module halisi tuliyo nayo

_sys.modules.setdefault("models", _models)

# (optional) kama ungependa kulinda pia `utils`, `internal`, `ratelimit` n.k.:
from . import utils as _utils

_sys.modules.setdefault("utils", _utils)
from . import internal as _internal

_sys.modules.setdefault("internal", _internal)
from . import ratelimit as _ratelimit

_sys.modules.setdefault("ratelimit", _ratelimit)
