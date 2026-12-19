"""Reading and writing the master profile in SQLite."""

import sqlite3
from datetime import datetime, timezone

from app.schemas.profile import Profile

UPSERT = """
INSERT INTO profile (session_id, data_json, updated_at)
VALUES (?, ?, ?)
ON CONFLICT(session_id) DO UPDATE SET
    data_json  = excluded.data_json,
    updated_at = excluded.updated_at
"""


def get_profile(conn: sqlite3.Connection, session_id: str) -> Profile | None:
    row = conn.execute(
        "SELECT data_json FROM profile WHERE session_id = ?", (session_id,)
    ).fetchone()
    if row is None:
        return None
    return Profile.model_validate_json(row["data_json"])


def save_profile(
    conn: sqlite3.Connection, session_id: str, profile: Profile
) -> Profile:
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(UPSERT, (session_id, profile.model_dump_json(), now))
    conn.commit()
    return profile