"""Erasing, exporting and restoring everything stored for one session."""

import sqlite3
from collections import defaultdict
from datetime import datetime, timezone

from app.schemas.analysis import SkillChoice
from app.schemas.backup import Backup, BackupJob, BackupTailoring
from app.schemas.tailoring import TailoredResume
from app.services import profile_store, skill_choices


def erase(conn: sqlite3.Connection, session_id: str) -> None:
    """Delete the profile, jobs (with their skill choices and tailored resumes) and layout of one session."""
    # Skill choices and tailored resumes are removed with their job (ON DELETE CASCADE).
    conn.execute("DELETE FROM jobs WHERE session_id = ?", (session_id,))
    conn.execute("DELETE FROM profile WHERE session_id = ?", (session_id,))
    conn.execute("DELETE FROM layouts WHERE session_id = ?", (session_id,))
    conn.commit()


class SessionNotEmpty(Exception):
    """A restore was asked for, but this session already has a profile or jobs."""


class IdAlreadyUsed(Exception):
    """A job or version id in the snapshot belongs to someone else's data."""


def export(conn: sqlite3.Connection, session_id: str) -> Backup:
    """Everything restorable about one session, as one snapshot.

    Reads each table once instead of once per job, because with Turso every query is a request over the network.
    """
    # Oldest first, so a restore saves everything in the order it was first made.
    job_rows = conn.execute(
        "SELECT * FROM jobs WHERE session_id = ? ORDER BY created_at, rowid", (session_id,)
    ).fetchall()
    choice_rows = conn.execute(
        "SELECT c.job_id, c.skill, c.choice FROM job_skill_choices c JOIN jobs j ON j.id = c.job_id "
        "WHERE j.session_id = ?",
        (session_id,),
    ).fetchall()
    version_rows = conn.execute(
        "SELECT t.id, t.job_id, t.created_at, t.data_json FROM tailorings t JOIN jobs j ON j.id = t.job_id "
        "WHERE j.session_id = ? ORDER BY t.created_at, t.rowid",
        (session_id,),
    ).fetchall()

    choices: dict[str, dict[str, SkillChoice]] = defaultdict(dict)
    for row in choice_rows:
        if row["choice"] in skill_choices.CHOICES:
            choices[row["job_id"]][row["skill"]] = row["choice"]
    versions: dict[str, list[BackupTailoring]] = defaultdict(list)
    for row in version_rows:
        resume = TailoredResume.model_validate_json(row["data_json"])
        versions[row["job_id"]].append(BackupTailoring(id=row["id"], created_at=row["created_at"], resume=resume))

    return Backup(
        version=1,
        saved_at=datetime.now(timezone.utc),
        profile=profile_store.get_profile(conn, session_id),
        jobs=[
            BackupJob(
                id=row["id"],
                title=row["title"],
                company=row["company"],
                text=row["jd_text"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                skill_choices=choices[row["id"]],
                tailorings=versions[row["id"]],
            )
            for row in job_rows
        ],
    )


# Rows per INSERT. SQLite allows about 32,000 values in one statement, and the widest table here has 7 columns.
ROWS_PER_INSERT = 500


def _insert_rows(conn: sqlite3.Connection, table: str, columns: tuple[str, ...], rows: list[tuple]) -> None:
    """Insert many rows with few statements. Table and column names come from this file, never from a user."""
    one_row = f"({', '.join('?' * len(columns))})"
    for start in range(0, len(rows), ROWS_PER_INSERT):
        chunk = rows[start : start + ROWS_PER_INSERT]
        conn.execute(
            f"INSERT INTO {table} ({', '.join(columns)}) VALUES {', '.join([one_row] * len(chunk))}",
            [value for row in chunk for value in row],
        )


def restore(conn: sqlite3.Connection, session_id: str, backup: Backup) -> None:
    """Put a snapshot back into a session that has nothing saved. All of it is saved, or none of it."""
    has_profile = profile_store.get_profile(conn, session_id) is not None
    has_jobs = conn.execute("SELECT 1 FROM jobs WHERE session_id = ? LIMIT 1", (session_id,)).fetchone()
    if has_profile or has_jobs:
        raise SessionNotEmpty

    try:
        with conn:
            if backup.profile is not None:
                conn.execute(
                    "INSERT INTO profile (session_id, data_json, updated_at) VALUES (?, ?, ?)",
                    (session_id, backup.profile.model_dump_json(), datetime.now(timezone.utc).isoformat()),
                )
            _insert_rows(
                conn,
                "jobs",
                ("id", "session_id", "title", "company", "jd_text", "created_at", "updated_at"),
                [
                    (job.id, session_id, job.title, job.company, job.text, job.created_at.isoformat(), job.updated_at.isoformat())
                    for job in backup.jobs
                ],
            )
            _insert_rows(
                conn,
                "job_skill_choices",
                ("job_id", "skill", "choice"),
                [(job.id, skill, choice) for job in backup.jobs for skill, choice in job.skill_choices.items()],
            )
            _insert_rows(
                conn,
                "tailorings",
                ("id", "job_id", "created_at", "data_json"),
                [
                    (version.id, job.id, version.created_at.isoformat(), version.resume.model_dump_json())
                    for job in backup.jobs
                    for version in job.tailorings
                ],
            )
    except sqlite3.IntegrityError as error:
        raise IdAlreadyUsed from error