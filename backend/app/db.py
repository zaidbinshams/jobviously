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

CREATE TABLE IF NOT EXISTS jobs (
    id         TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    title      TEXT NOT NULL,
    company    TEXT NOT NULL,
    jd_text    TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_jobs_session ON jobs (session_id, created_at);

-- What the user decided about a skill a job asks for and the profile lacks, for that job only.
-- (Adding a skill to the profile for good is not stored here: it changes the profile itself.)
CREATE TABLE IF NOT EXISTS job_skill_choices (
    job_id TEXT NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    skill  TEXT NOT NULL,
    choice TEXT NOT NULL CHECK (choice IN ('this_job', 'ignored')),
    PRIMARY KEY (job_id, skill)
);

-- The tailored resume of a job. A job has one for now; it is a table of its own so that keeping several versions later needs no change here.
CREATE TABLE IF NOT EXISTS tailorings (
    id         TEXT PRIMARY KEY,
    job_id     TEXT NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    data_json  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tailorings_job ON tailorings (job_id, created_at);

-- The resume layout a user uploaded as LaTeX, already turned into a template. One per session.
CREATE TABLE IF NOT EXISTS layouts (
    session_id    TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    template      TEXT NOT NULL,
    pages         INTEGER NOT NULL,
    notes_json    TEXT NOT NULL,
    left_out_json TEXT NOT NULL,
    created_at    TEXT NOT NULL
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