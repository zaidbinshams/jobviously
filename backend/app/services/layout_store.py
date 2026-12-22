"""Saving the uploaded layout in SQLite. Every query is limited to one session; a session has one layout."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

from app.schemas.layout import CustomLayout


@dataclass
class StoredLayout:
    name: str
    template: str
    pages: int
    notes: list[str]
    left_out: list[str]
    created_at: datetime

    def to_custom(self) -> CustomLayout:
        """What the app shows. The template itself stays on the server."""
        return CustomLayout(
            name=self.name,
            created_at=self.created_at,
            pages=self.pages,
            notes=self.notes,
            left_out=self.left_out,
        )


def _to_layout(row: sqlite3.Row) -> StoredLayout:
    return StoredLayout(
        name=row["name"],
        template=row["template"],
        pages=row["pages"],
        notes=json.loads(row["notes_json"]),
        left_out=json.loads(row["left_out_json"]),
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def get(conn: sqlite3.Connection, session_id: str) -> StoredLayout | None:
    row = conn.execute("SELECT * FROM layouts WHERE session_id = ?", (session_id,)).fetchone()
    return None if row is None else _to_layout(row)


def save(
    conn: sqlite3.Connection,
    session_id: str,
    *,
    name: str,
    template: str,
    pages: int,
    notes: list[str],
    left_out: list[str],
) -> StoredLayout:
    """Save the layout, replacing an earlier one."""
    now = datetime.now(timezone.utc).isoformat()
    with conn:
        conn.execute(
            "INSERT INTO layouts (session_id, name, template, pages, notes_json, left_out_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(session_id) DO UPDATE SET name = excluded.name, template = excluded.template, "
            "pages = excluded.pages, notes_json = excluded.notes_json, "
            "left_out_json = excluded.left_out_json, created_at = excluded.created_at",
            (session_id, name, template, pages, json.dumps(notes), json.dumps(left_out), now),
        )
    saved = get(conn, session_id)
    assert saved is not None
    return saved


def delete(conn: sqlite3.Connection, session_id: str) -> bool:
    with conn:
        cursor = conn.execute("DELETE FROM layouts WHERE session_id = ?", (session_id,))
    return cursor.rowcount > 0