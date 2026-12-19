"""SQLite setup using Python's built-in sqlite3 (no extra dependency)."""

import sqlite3
from contextlib import closing
from pathlib import Path

from app.config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL UNIQUE,
    data_json  TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def get_db_path() -> Path:
    """Turn DATABASE_URL (sqlite:///./data/app.db) into a file path."""
    url = get_settings().database_url
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        raise ValueError("DATABASE_URL must start with sqlite:///")
    return Path(url.removeprefix(prefix))


def connect(path: Path | None = None) -> sqlite3.Connection:
    """Open a connection, creating the data folder if needed."""
    path = path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # check_same_thread=False: FastAPI may open the connection in one worker
    # thread and use it in another. Each request gets its own connection and
    # uses it one step at a time, so this is safe.
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path: Path | None = None) -> None:
    """Create tables if they don't exist yet. Safe to run on every startup."""
    with closing(connect(path)) as conn:
        conn.executescript(SCHEMA)
        conn.commit()