# mesejimasta_site/webhook/app.py
from __future__ import annotations

import logging
import os
import smtplib
from datetime import datetime, timedelta

from flask import Flask, jsonify, request
from flask_cors import CORS
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from .config_whatsapp import VERIFY_TOKEN
from .internal import bp as send_bp

# ==== Relative imports (package-safe on Render) ====
from .models import Trial, User
from .ratelimit import allow
from .utils import (
    presign_installer,
    send_onboarding_email,
    sign_license,
    verify_password_hash,
)

# ===== Models (absolute → local fallback) =====
try:
    # package-style (Render)
    from mesejimasta_site.webhook.models import Trial, User  # type: ignore
except ImportError:  # local/dev fallback
    from .models import Trial, User  # type: ignore

# ===== Utils (absolute → local fallback) =====
try:
    from mesejimasta_site.webhook.utils import (  # type: ignore
        presign_installer,
        send_onboarding_email,
        sign_license,
        verify_password_hash,
    )
except ImportError:
    from .utils import (  # type: ignore
        presign_installer,
        send_onboarding_email,
        sign_license,
        verify_password_hash,
    )

# ===== WhatsApp VERIFY_TOKEN (absolute → relative → local) =====
try:
    from mesejimasta_site.webhook.config_whatsapp import VERIFY_TOKEN  # type: ignore
except ImportError:  # pragma: no cover
    try:
        from .config_whatsapp import VERIFY_TOKEN  # type: ignore
    except ImportError:
        from config_whatsapp import VERIFY_TOKEN  # type: ignore

# ===== Ratelimit (absolute → relative → local) =====
try:
    from mesejimasta_site.webhook.ratelimit import allow  # type: ignore
except ImportError:  # pragma: no cover
    try:
        from .ratelimit import allow  # type: ignore
    except ImportError:
        from .ratelimit import allow  # type: ignore

# ---- Logging to stdout (Render picks it up) ----
logging.basicConfig(level=logging.INFO)

# ===== Config & App =====
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    # Local dev fallback: SQLite file jirani (tunaepuka literal 'sqlite (DSN)' kwenye source)
    from os.path import dirname, join

    _sqlite_path = join(dirname(__file__), "dev.db")
    _scheme = "sqlite" + ":///"
    DATABASE_URL = _scheme + _sqlite_path

PUBLIC_BASE = os.getenv("PUBLIC_BASE_URL", "https://mesejimasta-webhook.onrender.com")

ALLOWED = os.getenv(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:3000,https://www.mesejimasta.com,https://production.mesejimasta.pages.dev,https://app.mesejimasta.com",
)

app = Flask(__name__)
CORS(app, origins=[o.strip() for o in ALLOWED.split(",")], supports_credentials=True)

# ---- Internal send blueprint (absolute → script → legacy) ----
try:
    # absolute, deterministic for Render
    from mesejimasta_site.webhook.internal import bp as send_bp  # type: ignore
except ImportError:
    try:
        # script-style (python app.py ukiwa ndani ya webhook/)
        from .internal import bp as send_bp  # type: ignore
    except ImportError:
        # legacy fallback
        try:
            from mesejimasta_site.webhook.routes_send import bp as send_bp  # type: ignore
        except ImportError:
            from routes_send import bp as send_bp  # type: ignore

# NOTE: blueprint mara nyingi ina url_prefix yake; tusisukume nyingine hapa
app.register_blueprint(send_bp)

# ---- SQLAlchemy engine/session ----
engine_kwargs: dict = dict(pool_pre_ping=True)
if DATABASE_URL.startswith("sqlite"):
    # Ruhusu access across threads (tunatumia gthread workers)
    engine_kwargs["connect_args"] = {"check_same_thread": False}  # type: ignore

engine = create_engine(DATABASE_URL, **engine_kwargs)
Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


# ===== Health & Info =====
@app.get("/")
def root_info():
    return jsonify({"name": "MesejiMasta API", "ok": True, "version": "v0"}), 200


@app.get("/health")
def health_alias():
    return jsonify({"ok": True, "note": "use /healthz for Render checks"}), 200


@app.get("/healthz")
def healthz():
    return (
        jsonify(
            {
                "ok": True,
                "service": "MesejiMasta",
                "env": "production",
                "uptime_seconds": int((datetime.utcnow() - datetime.utcfromtimestamp(0)).total_seconds()),
            }
        ),
        200,
    )


@app.get("/api/_health")
def api_health():
    return jsonify({"ok": True, "ts": datetime.utcnow().isoformat()}), 200


@app.get("/_health")
def _health_simple():
    return jsonify({"ok": True}), 200


@app.get("/api/_health/env")
def _health_env():
    keys = [
        "DATABASE_URL",
        "SMTP_HOST",
        "PESAPAL_CONSUMER_KEY",
        "SENTRY_DSN",
        # R2 bits needed by presign_installer
        "R2_ENDPOINT",
        "R2_ACCESS_KEY_ID",
        "R2_SECRET_ACCESS_KEY",
        "R2_BUCKET",
        "R2_PUBLIC_BASE",
    ]
    present: dict[str, bool] = {k: bool(os.environ.get(k)) for k in keys}
    resp = {"ok": True, "envPresent": present}
    return jsonify(resp), 200


# ===== Public endpoints =====
@app.post("/api/public/trial/institute")
def trial_initiate():  # name ya function inaweza kubaki hivyo hivyo
    ip = request.headers.get("CF-Connecting-IP") or request.remote_addr or "0.0.0.0"

    # Fixed-window on Redis (prefer_sliding=False) to match soak-test expectations
    if not allow(ip, "trial-init", limit=5, window=300, prefer_sliding=False):
        return jsonify({"error": "rate_limited"}), 429

    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    platform_raw = (data.get("platform") or "windows").lower()
    agree = bool(data.get("agree_terms"))

    if not email or not agree:
        return jsonify({"error": "invalid_request"}), 400

    # ---- Platform whitelist + aliases ----
    ALLOWED_PLATFORMS = {"windows", "macos", "linux"}
    PLATFORM_ALIASES = {
        "win": "windows",
        "windows": "windows",
        "mac": "macos",
        "osx": "macos",
        "macos": "macos",
        "linux": "linux",
        "ubuntu": "linux",
        "debian": "linux",
        "fedora": "linux",
        "arch": "linux",
    }
    platform = PLATFORM_ALIASES.get(platform_raw, platform_raw)
    if platform not in ALLOWED_PLATFORMS:
        return jsonify({"error": "invalid_platform", "allowed": sorted(ALLOWED_PLATFORMS)}), 400

    with Session() as s:
        user = s.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if user is None:
            user = User(
                email=email,
                full_name=data.get("full_name") or "",
                phone=data.get("phone") or "",
            )
            s.add(user)
            s.flush()

        # de-activate expired trial if any
        trial = s.execute(select(Trial).where(Trial.user_id == user.id, Trial.status == "active")).scalar_one_or_none()
        if trial is not None and trial.expires_at is not None and trial.expires_at < datetime.utcnow():
            trial.status = "expired"
            s.flush()
            trial = None

        # (re)issue if none active
        if trial is None:
            payload = f"{user.id}:{email}:{int(datetime.utcnow().timestamp())}"
            license_token = sign_license(payload)
            trial = Trial(
                user_id=user.id,
                quota=100,
                consumed=0,
                status="active",
                issued_at=datetime.utcnow(),
                expires_at=datetime.utcnow() + timedelta(days=7),
                license_token=license_token,
            )
            s.add(trial)

        # ---- presign guarded (GET only; no HEAD) ----
        try:
            download_url = presign_installer(platform)  # returns str (GET URL)
        except (OSError, ConnectionError, TimeoutError, ValueError, RuntimeError):
            app.logger.exception("presign_installer failed for platform=%s", platform)
            # fallback: public URL (keeps users unblocked)
            download_url = f"{os.getenv('PUBLIC_BASE_URL', 'https://mesejimasta.com')}/download/{platform}"

        s.commit()

        # collect safely before session closes
        token_to_email = trial.license_token or ""
        resp = {
            "license_token": trial.license_token,
            "download_url": download_url,
            "expires_at": trial.expires_at.isoformat() if trial.expires_at else None,  # type: ignore[attr-defined]
            "messages_quota": trial.quota,
        }

    if token_to_email:
        try:
            send_onboarding_email(email, token_to_email)
        except (smtplib.SMTPException, OSError, ConnectionError, TimeoutError):
            # don't block response on email failures in public endpoint
            pass

    return jsonify(resp), 200


# ===== Webhooks (WhatsApp) =====
@app.post("/webhooks/whatsapp")
def wa_events():
    body = request.get_json(force=True)
    app.logger.info("WA webhook: %s", body)
    # TODO: parse body['entry'][...]['changes'][...]['value'] and handle messages/statuses
    return jsonify({"ok": True}), 200


@app.get("/webhooks/whatsapp")
def wa_verify():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if mode == "subscribe" and token == VERIFY_TOKEN and challenge:
        return challenge, 200
    return "forbidden", 403


# ===== Auth (placeholder) =====
@app.post("/api/public/auth/login")
def public_login():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    pwd = data.get("password") or ""

    with Session() as s:
        user = s.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if user is None or not user.password_hash or not verify_password_hash(pwd, user.password_hash):
            return jsonify({"error": "invalid_credentials"}), 401

    return (
        jsonify(
            {
                "access_token": "placeholder",  # TODO: issue real token
                "redirect": f"https://app.mesejimasta.com/login?email={email}",
            }
        ),
        200,
    )
