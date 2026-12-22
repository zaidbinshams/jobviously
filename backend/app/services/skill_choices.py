"""The user's per-job decisions about skills their profile lacks. Every query is limited to one job."""

import sqlite3
from typing import get_args

from app.schemas.analysis import SkillChoice

CHOICES = set(get_args(SkillChoice))


def get_choices(conn: sqlite3.Connection, job_id: str) -> dict[str, SkillChoice]:
    rows = conn.execute("SELECT skill, choice FROM job_skill_choices WHERE job_id = ?", (job_id,)).fetchall()
    return {row["skill"]: row["choice"] for row in rows if row["choice"] in CHOICES}


def set_choice(conn: sqlite3.Connection, job_id: str, skill: str, choice: SkillChoice | None) -> None:
    """Remember a decision, replace an earlier one, or (with None) forget it."""
    if choice is None:
        conn.execute("DELETE FROM job_skill_choices WHERE job_id = ? AND skill = ?", (job_id, skill))
    else:
        conn.execute(
            "INSERT INTO job_skill_choices (job_id, skill, choice) VALUES (?, ?, ?) "
            "ON CONFLICT(job_id, skill) DO UPDATE SET choice = excluded.choice",
            (job_id, skill, choice),
        )
    conn.commit()