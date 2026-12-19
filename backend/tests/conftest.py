"""Shared test setup: a client wired to a throwaway database."""

import pytest
from fastapi.testclient import TestClient

from app.db import connect, init_db
from app.deps import get_conn
from app.main import app


@pytest.fixture
def client(tmp_path):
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