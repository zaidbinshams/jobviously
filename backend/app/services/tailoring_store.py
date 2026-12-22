"""Saving the tailored resumes of a job in SQLite. Every query is limited to one job."""

import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

from app.schemas.tailoring import TailoredResume, Tailoring, TailoringSummary

# A job keeps this many versions. When another is saved, the oldest one goes.
MAX_VERSIONS = 10


def _to_tailoring(row: sqlite3.Row) -> Tailoring:
    return Tailoring(
        id=row["id"],
        job_id=row["job_id"],
        created_at=row["created_at"],
        resume=TailoredResume.model_validate_json(row["data_json"]),
    )


def _bullets_reworded(resume: TailoredResume) -> int:
    entries = [*resume.experience, *resume.additional_experience, *resume.leadership, *resume.projects]
    return sum(1 for entry in entries for bullet in entry.bullets if bullet.changed)


def get_latest(conn: sqlite3.Connection, job_id: str) -> Tailoring | None:
    row = conn.execute(
        "SELECT * FROM tailorings WHERE job_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1", (job_id,)
    ).fetchone()
    return None if row is None else _to_tailoring(row)


def get(conn: sqlite3.Connection, job_id: str, tailoring_id: str) -> Tailoring | None:
    """One saved version of this job, or None when the job has no version with that id."""
    row = conn.execute("SELECT * FROM tailorings WHERE job_id = ? AND id = ?", (job_id, tailoring_id)).fetchone()
    return None if row is None else _to_tailoring(row)


def list_versions(conn: sqlite3.Connection, job_id: str) -> list[TailoringSummary]:
    """Every saved version of this job, newest first."""
    rows = conn.execute("SELECT * FROM tailorings WHERE job_id = ? ORDER BY created_at DESC, rowid DESC", (job_id,))
    summaries = []
    for row in rows:
        saved = _to_tailoring(row)
        summaries.append(
            TailoringSummary(
                id=saved.id,
                job_id=saved.job_id,
                created_at=saved.created_at,
                bullets_reworded=_bullets_reworded(saved.resume),
                overview=saved.resume.overview,
            )
        )
    return summaries


def save(conn: sqlite3.Connection, job_id: str, resume: TailoredResume) -> Tailoring:
    """Save a new version. Earlier versions are kept, up to MAX_VERSIONS."""
    tailoring_id = uuid4().hex[:12]
    now = datetime.now(timezone.utc).isoformat()
    with conn:  # one transaction: an old version only goes when the new one is saved
        conn.execute(
            "INSERT INTO tailorings (id, job_id, created_at, data_json) VALUES (?, ?, ?, ?)",
            (tailoring_id, job_id, now, resume.model_dump_json()),
        )
        conn.execute(
            """
            DELETE FROM tailorings WHERE job_id = ? AND id NOT IN (
                SELECT id FROM tailorings WHERE job_id = ? ORDER BY created_at DESC, rowid DESC LIMIT ?
            )
            """,
            (job_id, job_id, MAX_VERSIONS),
        )
    saved = get(conn, job_id, tailoring_id)
    assert saved is not None
    return saved


def delete(conn: sqlite3.Connection, job_id: str, tailoring_id: str) -> bool:
    """Delete one version. False when the job has no version with that id."""
    with conn:
        cursor = conn.execute("DELETE FROM tailorings WHERE job_id = ? AND id = ?", (job_id, tailoring_id))
    return cursor.rowcount > 0