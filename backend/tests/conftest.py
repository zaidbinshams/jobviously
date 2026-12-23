"""Shared test setup."""

import pytest
from fastapi.testclient import TestClient

from app import limits
from app.config import Settings
from app.db import connect, init_db
from app.deps import get_conn
from app.main import app
from app.services import gemini


@pytest.fixture(autouse=True)
def pinned_gemini_settings(monkeypatch):
    """Tests must never depend on the developer's real .env (key, models)."""
    settings = Settings(
        _env_file=None,
        gemini_api_key="test-key",
        gemini_model="primary-model",
        gemini_fallback_models="",
    )
    monkeypatch.setattr(gemini, "get_settings", lambda: settings)
    monkeypatch.setattr(gemini, "RETRY_DELAY_S", 0)  # no real waiting in tests


@pytest.fixture(autouse=True)
def fresh_limits():
    """Every test starts with nobody having used anything, whatever other tests did."""
    limits.limiter.reset()


@pytest.fixture
def client(tmp_path):
    """A client wired to a throwaway database."""
    db_file = tmp_path / "test.db"
    init_db(db_file)

    def override_get_conn():
        conn = connect(db_file)
        try:
            yield conn
        finally:
            conn.close()

    app.dependency_overrides[get_conn] = override_get_conn
    yield TestClient(app)
    app.dependency_overrides.clear()