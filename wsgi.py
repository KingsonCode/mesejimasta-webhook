# mesejimasta_site/webhook/wsgi.py
from __future__ import annotations

# ----- stdlib -----
import importlib
import os
import sys
import traceback
from pathlib import Path

# ----- third-party -----
from flask import Flask, jsonify

# ----- PATH SETUP -----
THIS_DIR = Path(__file__).resolve().parent  # .../mesejimasta_site/webhook
SITE_DIR = THIS_DIR.parent  # .../mesejimasta_site
REPO_ROOT = THIS_DIR.parents[1]  # .../mesejimasta_app

for p in (str(THIS_DIR), str(SITE_DIR), str(REPO_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

# ----- .env (optional) -----
try:
    from dotenv import load_dotenv  # type: ignore
except ImportError:
    load_dotenv = None
if load_dotenv:
    load_dotenv()

# ----- DEV FLAGS -----
APP_MINIMAL = os.getenv("APP_MINIMAL", "0") == "1"
APP_BOOT_FALLBACK = os.getenv("APP_BOOT_FALLBACK", "0") == "1"
APP_ERROR_MW = os.getenv("APP_ERROR_MW", "0") == "1"  # enable global error middleware (dev)

# ----- BUILD APP -----
if APP_MINIMAL:
    # Minimal app: bypass blueprints/middlewares to isolate boot issues
    app = Flask(__name__)

    @app.route("/healthz", methods=["GET"])
    def _healthz_min():
        return jsonify({"ok": True, "mode": "minimal"})

    @app.route("/debug/env-lite", methods=["GET"])
    def _env_min():
        keys = ["LICENSE_PUBLIC_KEY_B64", "LICENSE_PRIVATE_KEY_B64"]
        return jsonify({k: ("<set>" if os.environ.get(k) else "<missing>") for k in keys})

else:
    # Normal path: import server & create_app
    try:
        server_mod = importlib.import_module("server")
    except ModuleNotFoundError as err:
        app = Flask(__name__)

        @app.route("/")
        def _boot_missing_server(err=err):  # capture for Ruff & closures
            return jsonify({"boot_error": f"Module 'server' not found: {err}"}), 500

    else:
        if not hasattr(server_mod, "create_app"):
            app = Flask(__name__)

            @app.route("/")
            def _boot_missing_factory():
                return jsonify({"boot_error": "Attribute 'create_app' not found in 'server' module"}), 500
        else:
            if APP_BOOT_FALLBACK:
                try:
                    app = server_mod.create_app()
                except Exception as err:  # noqa: BLE001 - dev fallback to expose boot errors in HTTP
                    tb = traceback.format_exc()
                    app = Flask(__name__)

                    @app.route("/")
                    def _boot_failed(err=err, tb=tb):  # capture for Ruff & closures
                        return jsonify({"boot_error": str(err), "traceback": tb}), 500
            else:
                # Let exceptions surface normally for clear console tracebacks
                app = server_mod.create_app()


# ----- ALWAYS-ON DEBUG HELPERS -----
@app.route("/healthz", methods=["GET"])
def _healthz():
    return jsonify({"ok": True, "mode": "normal" if not APP_MINIMAL else "minimal"})


@app.route("/debug/env-lite", methods=["GET"])
def _debug_env_lite():
    keys = ["LICENSE_PUBLIC_KEY_B64", "LICENSE_PRIVATE_KEY_B64"]
    return jsonify({k: ("<set>" if os.environ.get(k) else "<missing>") for k in keys})


# Optional: global error middleware (dev only; off by default)
if APP_ERROR_MW:

    @app.errorhandler(Exception)  # noqa: BLE001 - dev-only global error JSON
    def _handle_unhandled(err: Exception):
        traceback.print_exc()
        return jsonify({"detail": str(err)}), 500


@app.get("/__routes")
def __routes():
    return jsonify(sorted([str(r) for r in app.url_map.iter_rules()]))


# ----- WSGI ENTRYPOINTS -----
application = app
__all__ = ["application", "app"]

if __name__ == "__main__":
    # Run Flask dev server (no uvicorn) for crystal-clear tracebacks
    app.run(host="127.0.0.1", port=8000, debug=True)

# ASGI adapter so uvicorn can serve this Flask (WSGI) app.
try:
    from asgiref.wsgi import WsgiToAsgi

    asgi_app = WsgiToAsgi(app)
except Exception:  # noqa: BLE001
    asgi_app = None  # asgiref not installed? use Flask dev server or a WSGI server
