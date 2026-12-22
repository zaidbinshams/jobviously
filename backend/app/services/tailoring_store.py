"""Saving the tailored resume of a job in SQLite. Every query is limited to one job."""

import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

from app.schemas.tailoring import TailoredResume, Tailoring


def _to_tailoring(row: sqlite3.Row) -> Tailoring:
    return Tailoring(
        id=row["id"],
        job_id=row["job_id"],
        created_at=row["created_at"],
        resume=TailoredResume.model_validate_json(row["data_json"]),
    )


def get_latest(conn: sqlite3.Connection, job_id: str) -> Tailoring | None:
    row = conn.execute(
        "SELECT * FROM tailorings WHERE job_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1", (job_id,)
    ).fetchone()
    return None if row is None else _to_tailoring(row)


def save(conn: sqlite3.Connection, job_id: str, resume: TailoredResume) -> Tailoring:
    """Save a new tailored resume. For now a job keeps one: it replaces the earlier one."""
    tailoring_id = uuid4().hex[:12]
    now = datetime.now(timezone.utc).isoformat()
    with conn:  # one transaction: the old result is never lost unless the new one is saved
        conn.execute("DELETE FROM tailorings WHERE job_id = ?", (job_id,))
        conn.execute(
            "INSERT INTO tailorings (id, job_id, created_at, data_json) VALUES (?, ?, ?, ?)",
            (tailoring_id, job_id, now, resume.model_dump_json()),
        )
    saved = get_latest(conn, job_id)
    assert saved is not None
    return saved