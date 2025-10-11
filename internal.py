# mesejimasta_site/webhook/internal.py
import os

import requests
from flask import Blueprint, Request, jsonify, request  # <-- ONGEZA Request

ADMIN_API_TOKEN = os.environ.get("ADMIN_API_TOKEN", "")
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_ID = os.environ.get("WHATSAPP_PHONE_ID", "")

bp = Blueprint("internal", __name__)


def _auth_ok(req: Request) -> bool:  # <-- Badilisha request -> Request
    auth = req.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return False
    token = auth.split(" ", 1)[1].strip()
    return bool(ADMIN_API_TOKEN) and token == ADMIN_API_TOKEN


@bp.route("/internal/send", methods=["POST", "OPTIONS"])
def internal_send():
    # CORS preflight
    if request.method == "OPTIONS":
        return (
            "",
            200,
            {
                "Access-Control-Allow-Origin": request.headers.get("Origin", "*"),
                "Access-Control-Allow-Credentials": "true",
                "Access-Control-Allow-Headers": "authorization, content-type",
                "Access-Control-Allow-Methods": "POST, OPTIONS",
            },
        )

    # CORS actual
    cors_headers = {
        "Access-Control-Allow-Origin": request.headers.get("Origin", "*"),
        "Access-Control-Allow-Credentials": "true",
        "Vary": "Origin",
    }

    if not _auth_ok(request):
        return (jsonify({"ok": False, "error": "unauthorized"}), 401, cors_headers)

    payload = request.get_json(force=True, silent=True) or {}
    msg_type = payload.get("type")
    to = payload.get("to")
    if isinstance(to, list):
        to = to[0]
    if not to:
        return (jsonify({"ok": False, "error": "missing_to"}), 400, cors_headers)

    graph_url = f"https://graph.facebook.com/v20.0/{WHATSAPP_PHONE_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}"}

    # ---- TEXT
    if msg_type == "text":
        text = (payload.get("text") or "").strip()
        if not text:
            return (jsonify({"ok": False, "error": "missing_text"}), 400, cors_headers)
        body = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }

    # ---- TEMPLATE
    elif msg_type == "template":
        tpl = payload.get("template") or {}
        name = tpl.get("name")
        language = tpl.get("language") or {}
        if isinstance(language, str):
            language = {"code": language}
        components = tpl.get("components") or []
        if not name or not language.get("code"):
            return (jsonify({"ok": False, "error": "missing_template_fields"}), 400, cors_headers)
        body = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": {"name": name, "language": {"code": language["code"]}},
        }
        if components:
            body["template"]["components"] = components

    # ---- IMAGE
    elif msg_type == "image":
        img = payload.get("image") or {}
        link = (img.get("link") or "").strip()
        caption = img.get("caption")
        if not link.startswith("http"):
            return (jsonify({"ok": False, "error": "invalid_image_link"}), 400, cors_headers)
        body = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "image",
            "image": {"link": link},
        }
        if caption:
            body["image"]["caption"] = caption

    else:
        return (jsonify({"ok": False, "error": f"unsupported_type:{msg_type}"}), 400, cors_headers)

    try:
        resp = requests.post(graph_url, headers=headers, json=body, timeout=30)
        data = resp.json() if resp.content else None
        return (jsonify({"ok": resp.ok, "status": resp.status_code, "results": data}), resp.status_code, cors_headers)
    except requests.RequestException as e:
        return (jsonify({"ok": False, "error": "network_error", "detail": str(e)}), 502, cors_headers)
