"""Erasing, exporting and restoring everything stored for one session."""

import sqlite3
from datetime import datetime, timezone

from app.schemas.backup import Backup, BackupJob, BackupTailoring
from app.services import job_store, profile_store, skill_choices, tailoring_store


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
    """Everything restorable about one session, as one snapshot."""
    jobs = []
    for summary in job_store.list_jobs(conn, session_id):
        job = job_store.get_job(conn, session_id, summary.id)
        assert job is not None
        saved = [
            BackupTailoring(id=v.id, created_at=v.created_at, resume=v.resume)
            for v in _tailorings(conn, job.id)
        ]
        jobs.append(
            BackupJob(
                id=job.id,
                title=job.title,
                company=job.company,
                text=job.text,
                created_at=job.created_at,
                updated_at=job.updated_at,
                skill_choices=skill_choices.get_choices(conn, job.id),
                tailorings=saved,
            )
        )
    # Oldest first, so a restore saves them in the order they were first made.
    jobs.reverse()
    return Backup(
        version=1,
        saved_at=datetime.now(timezone.utc),
        profile=profile_store.get_profile(conn, session_id),
        jobs=jobs,
    )


def _tailorings(conn: sqlite3.Connection, job_id: str):
    """A job's saved versions, oldest first."""
    versions = []
    for summary in reversed(tailoring_store.list_versions(conn, job_id)):
        version = tailoring_store.get(conn, job_id, summary.id)
        assert version is not None
        versions.append(version)
    return versions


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
            for job in backup.jobs:
                conn.execute(
                    "INSERT INTO jobs (id, session_id, title, company, jd_text, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (job.id, session_id, job.title, job.company, job.text, job.created_at.isoformat(), job.updated_at.isoformat()),
                )
                for skill, choice in job.skill_choices.items():
                    conn.execute(
                        "INSERT INTO job_skill_choices (job_id, skill, choice) VALUES (?, ?, ?)", (job.id, skill, choice)
                    )
                for version in job.tailorings:
                    conn.execute(
                        "INSERT INTO tailorings (id, job_id, created_at, data_json) VALUES (?, ?, ?, ?)",
                        (version.id, job.id, version.created_at.isoformat(), version.resume.model_dump_json()),
                    )
    except sqlite3.IntegrityError as error:
        raise IdAlreadyUsed from error