# mesejimasta_site/webhook/routes_send.py
import os

import requests
from flask import Blueprint, jsonify, request

bp = Blueprint("send", __name__, url_prefix="/internal")

ADMIN_TOKEN = os.getenv("ADMIN_API_TOKEN")
WABA_PHONE_NUMBER_ID = os.getenv("WABA_PHONE_NUMBER_ID")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")


def _auth_ok(req):
    auth = req.headers.get("authorization", "")
    return bool(ADMIN_TOKEN and auth.startswith("Bearer ") and auth.split(" ", 1)[1] == ADMIN_TOKEN)


@bp.route("/send", methods=["POST"])
def send():
    if not _auth_ok(request):
        return jsonify({"ok": False, "error": "unauthorized"}), 401

    data = request.get_json(force=True) or {}
    to_list = data.get("to") or []
    if not to_list:
        return jsonify({"ok": False, "error": "to_required"}), 422

    kind = (data.get("type") or data.get("kind") or "text").lower()

    results = []
    for to in to_list:
        payload = {"messaging_product": "whatsapp", "to": to}

        if kind == "text":
            text = (data.get("text") or "").strip()
            if not text:
                return jsonify({"ok": False, "error": "text_required"}), 422
            payload.update({"type": "text", "text": {"body": text}})
        elif kind == "template":
            tpl = data.get("template") or {}
            # expected: { "name":"hello_world", "language":"en_US", "components":[ ... ] }
            payload.update({"type": "template", "template": tpl})
        else:
            return jsonify({"ok": False, "error": f"unsupported_type:{kind}"}), 422

        r = requests.post(
            f"https://graph.facebook.com/v20.0/{WABA_PHONE_NUMBER_ID}/messages",
            headers={"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"},
            json=payload,
            timeout=20,
        )
        try:
            results.append(r.json())
        except Exception:  # noqa: BLE001
            results.append({"status_code": r.status_code, "text": r.text})

    return jsonify({"ok": True, "count": len(results), "results": results})
