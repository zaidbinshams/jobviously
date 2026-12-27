"""The Turso connection, tested with a local SQLite file standing in for the server."""

import sqlite3

import pytest
import turso_serverless
from fastapi.testclient import TestClient

from app import db, turso
from app.config import Settings
from app.deps import get_conn
from app.main import app


@pytest.fixture
def opened(tmp_path, monkeypatch):
    """Replaces the driver's connect(). Returns the connections opened so far."""
    connections = []

    def connect(url, *, auth_token):
        conn = sqlite3.connect(tmp_path / "turso.db", check_same_thread=False)
        connections.append(conn)
        return conn

    monkeypatch.setattr(turso.turso_serverless, "connect", connect)
    monkeypatch.setattr(turso.turso_serverless, "Row", sqlite3.Row)
    monkeypatch.setattr(turso.socket, "setdefaulttimeout", lambda seconds: None)
    return connections


@pytest.fixture
def clock():
    class Clock:
        now = 100.0

        def __call__(self):
            return self.now

    return Clock()


@pytest.fixture
def conn(opened, clock):
    conn = turso.TursoConnection("libsql://test", "token", clock)
    conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, text TEXT)")
    return conn


def count(conn):
    return conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]


def test_connects_only_when_it_is_used(opened):
    turso.TursoConnection("libsql://test", "token").close()
    assert opened == []


def test_replaces_a_connection_that_was_idle_too_long(conn, opened, clock):
    clock.now += turso.MAX_IDLE_S - 1
    conn.execute("SELECT 1")
    assert len(opened) == 1

    clock.now += turso.MAX_IDLE_S + 1
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1  # also switched on for the new one
    assert len(opened) == 2


def test_never_replaces_a_connection_during_a_transaction(conn, opened, clock):
    with conn:
        conn.execute("INSERT INTO notes (text) VALUES ('a')")
        clock.now += turso.MAX_IDLE_S + 1
        conn.execute("INSERT INTO notes (text) VALUES ('b')")
    assert len(opened) == 1
    assert count(conn) == 2


def test_an_error_undoes_the_whole_transaction(conn):
    with pytest.raises(ValueError), conn:
        conn.execute("INSERT INTO notes (text) VALUES ('a')")
        raise ValueError
    assert count(conn) == 0


@pytest.mark.parametrize(
    ("raised", "expected"),
    [
        (turso_serverless.IntegrityError("taken"), sqlite3.IntegrityError),
        (turso_serverless.OperationalError("down"), sqlite3.OperationalError),
        (TimeoutError("slow"), sqlite3.OperationalError),
    ],
)
def test_driver_errors_become_sqlite3_errors(monkeypatch, opened, raised, expected):
    def fail(url, *, auth_token):
        raise raised

    monkeypatch.setattr(turso.turso_serverless, "connect", fail)
    with pytest.raises(expected):
        turso.TursoConnection("libsql://test", "token").execute("SELECT 1")


def test_turso_is_used_only_when_it_is_set_and_no_file_is_named(monkeypatch, opened, tmp_path):
    settings = Settings(_env_file=None, turso_database_url="libsql://test", turso_auth_token="secret")
    monkeypatch.setattr(db, "get_settings", lambda: settings)

    assert isinstance(db.connect(), turso.TursoConnection)
    assert isinstance(db.connect(tmp_path / "local.db"), sqlite3.Connection)
    assert "secret" not in repr(settings)


def test_an_unreachable_database_gives_a_clear_answer():
    def broken_conn():
        raise sqlite3.OperationalError("request to https://private-address failed")

    app.dependency_overrides[get_conn] = broken_conn
    try:
        response = TestClient(app).get("/api/jobs", headers={"X-Session-Id": "test-session"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert "try again" in response.json()["detail"]
    assert "private-address" not in response.text
