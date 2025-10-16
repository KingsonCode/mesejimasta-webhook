from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Generator

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


@pytest.fixture(scope="function")
def app(tmp_path, monkeypatch) -> Generator:
    monkeypatch.delenv("ADMIN_ALLOW_IF_UNCONFIGURED", raising=False)
    monkeypatch.setenv("ADMIN_ALLOW_IF_UNCONFIGURED", "0")

    appdata = tmp_path / ".mm"
    appdata.mkdir(exist_ok=True)
    monkeypatch.setenv("MM_APPDATA", str(appdata))
    monkeypatch.setenv("WEBHOOK_DB", str(tmp_path / "events.db"))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/app.db")

    # ✅ correct factory location
    from mesejimasta_site.webhook.app import create_app  # noqa: E402

    app = create_app()
    app.config.update(TESTING=True)
    yield app

    shutil.rmtree(appdata, ignore_errors=True)


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin_headers(monkeypatch):
    def _build(token: str | None = None) -> dict[str, str]:
        if token is None:
            token = os.getenv("ADMIN_TOKEN", "")
        return {"Authorization": f"Bearer {token}"} if token else {}

    return _build
