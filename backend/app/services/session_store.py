"""Erasing everything stored for one session."""

import sqlite3


def erase(conn: sqlite3.Connection, session_id: str) -> None:
    """Delete the profile, jobs (with their skill choices and tailored resumes) and layout of one session."""
    # Skill choices and tailored resumes are removed with their job (ON DELETE CASCADE).
    conn.execute("DELETE FROM jobs WHERE session_id = ?", (session_id,))
    conn.execute("DELETE FROM profile WHERE session_id = ?", (session_id,))
    conn.execute("DELETE FROM layouts WHERE session_id = ?", (session_id,))
    conn.commit()