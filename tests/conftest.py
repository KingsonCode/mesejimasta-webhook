from __future__ import annotations

import os
import sys
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# 1) Ongeza mzizi wa "webhook" kwenye sys.path ili `from app...` ifanye kazi
#    Hii inamaanisha tutafanya imports kama `from app.main import app`
ROOT = Path(__file__).resolve().parents[1]  # ...\mesejimasta_site\webhook
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("PYTHONPATH", str(ROOT))


def _load_app():
    """
    Jaribu kwanza factory `create_app()`, ukikosa tumia instance `app`.
    Rekebisha 'app.main' kuwa 'app.api' ikibidi kama entrypoint yako ni api.py.
    """
    try:
        from app.main import create_app  # type: ignore

        return create_app()
    except Exception:
        from app.main import app  # type: ignore

        return app


@pytest.fixture(scope="function")
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator:
    # Env za test (SQLite ya muda, appdata ya muda)
    appdata = tmp_path / ".mm"
    appdata.mkdir(exist_ok=True)
    monkeypatch.setenv("MM_APPDATA", str(appdata))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/app.db")

    # (ikihitajika kwa routes zako)
    monkeypatch.delenv("ADMIN_ALLOW_IF_UNCONFIGURED", raising=False)
    monkeypatch.setenv("ADMIN_ALLOW_IF_UNCONFIGURED", "0")

    yield _load_app()


@pytest.fixture()
def client(app) -> TestClient:
    return TestClient(app)


@pytest.fixture()
def admin_headers(monkeypatch: pytest.MonkeyPatch):
    def _build(token: str | None = None) -> dict[str, str]:
        if token is None:
            token = os.getenv("ADMIN_TOKEN", "")
        return {"Authorization": f"Bearer {token}"} if token else {}

    return _build
