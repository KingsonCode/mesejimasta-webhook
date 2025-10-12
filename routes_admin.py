from __future__ import annotations

from flask import Blueprint

from .admin_guard import require_admin

bp = Blueprint("admin", __name__)


@bp.get("/admin/ping")
@require_admin
def admin_ping():
    return {"ok": True, "msg": "pong"}
