"""Reading and writing saved jobs in SQLite. Every query is limited to one session."""

import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

from app.schemas.jobs import MAX_JOBS_PER_SESSION, Job, JobInput, JobSummary

SUMMARY_COLUMNS = "id, title, company, created_at, updated_at"


class JobLimitReached(Exception):
    """The session already has the maximum number of saved jobs."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _to_job(row: sqlite3.Row) -> Job:
    return Job(
        id=row["id"],
        title=row["title"],
        company=row["company"],
        text=row["jd_text"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def list_jobs(conn: sqlite3.Connection, session_id: str) -> list[JobSummary]:
    """This session's jobs, newest first, without the description text."""
    rows = conn.execute(
        f"SELECT {SUMMARY_COLUMNS} FROM jobs WHERE session_id = ? "
        "ORDER BY created_at DESC, rowid DESC",
        (session_id,),
    ).fetchall()
    return [JobSummary(**dict(row)) for row in rows]


def get_job(conn: sqlite3.Connection, session_id: str, job_id: str) -> Job | None:
    row = conn.execute(
        "SELECT * FROM jobs WHERE id = ? AND session_id = ?", (job_id, session_id)
    ).fetchone()
    return None if row is None else _to_job(row)


def create_job(conn: sqlite3.Connection, session_id: str, data: JobInput) -> Job:
    (count,) = conn.execute(
        "SELECT COUNT(*) FROM jobs WHERE session_id = ?", (session_id,)
    ).fetchone()
    if count >= MAX_JOBS_PER_SESSION:
        raise JobLimitReached

    job_id = uuid4().hex[:12]
    now = _now()
    conn.execute(
        "INSERT INTO jobs (id, session_id, title, company, jd_text, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (job_id, session_id, data.title, data.company, data.text, now, now),
    )
    conn.commit()
    job = get_job(conn, session_id, job_id)
    assert job is not None
    return job


def update_job(
    conn: sqlite3.Connection, session_id: str, job_id: str, data: JobInput
) -> Job | None:
    cursor = conn.execute(
        "UPDATE jobs SET title = ?, company = ?, jd_text = ?, updated_at = ? "
        "WHERE id = ? AND session_id = ?",
        (data.title, data.company, data.text, _now(), job_id, session_id),
    )
    conn.commit()
    if cursor.rowcount == 0:
        return None
    return get_job(conn, session_id, job_id)


def delete_job(conn: sqlite3.Connection, session_id: str, job_id: str) -> bool:
    cursor = conn.execute(
        "DELETE FROM jobs WHERE id = ? AND session_id = ?", (job_id, session_id)
    )
    conn.commit()
    return cursor.rowcount > 0