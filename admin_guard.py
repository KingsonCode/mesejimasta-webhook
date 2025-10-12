from __future__ import annotations

import hmac
import os
from collections.abc import Callable, Iterable
from functools import wraps
from typing import Any

from flask import Request, current_app, jsonify, request


def _extract_provided_token(req: Request) -> str:
    """Chukua token kutoka headers mbalimbali (Bearer/X-Admin-Token/X-Admin-Secret/X-Cron-Secret/X-API-Key)."""
    auth = (req.headers.get("Authorization") or "").strip()
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()

    for h in ("X-Admin-Token", "X-Admin-Secret", "X-Cron-Secret", "X-API-Key"):
        v = req.headers.get(h)
        if v:
            return v.strip()

    return ""


def _expected_tokens() -> list[str]:
    """
    Ruhusu multiple tokens:
    - ADMIN_TOKEN (mpya)
    - ADMIN_TOKEN_OLD (wakati wa rotation)
    - ADMIN_TOKENS (CSV), hiari
    """
    toks: list[str] = []
    for k in ("ADMIN_TOKEN", "ADMIN_TOKEN_OLD"):
        t = (os.getenv(k) or "").strip()
        if t:
            toks.append(t)

    multi = (os.getenv("ADMIN_TOKENS") or "").strip()
    if multi:
        toks.extend([x.strip() for x in multi.split(",") if x.strip()])

    # toa duplicates huku ukihifadhi mpangilio
    seen: set[str] = set()
    uniq: list[str] = []
    for t in toks:
        if t not in seen:
            uniq.append(t)
            seen.add(t)
    return uniq


def _match_any_token(provided: str, expected: Iterable[str]) -> bool:
    return bool(provided) and any(hmac.compare_digest(provided, t) for t in expected)


def require_admin(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator ya kulinda admin routes. Hairetui exceptions; inarudisha 401/403/503 JSON."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any):
        exp = _expected_tokens()
        if not exp:
            current_app.logger.error("Admin token env missing.")
            return jsonify(ok=False, error="server_misconfigured"), 503

        provided = _extract_provided_token(request)
        if not provided:
            return jsonify(ok=False, error="missing_credentials"), 401

        if not _match_any_token(provided, exp):
            current_app.logger.warning("Admin auth mismatch from %s", request.remote_addr)
            return jsonify(ok=False, error="forbidden"), 403

        return fn(*args, **kwargs)

    return wrapper


__all__ = ["require_admin"]
