"""Reusable FastAPI dependencies: a database connection and the session id."""

import sqlite3
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Header

from app.db import connect

SESSION_ID_PATTERN = r"^[A-Za-z0-9_-]{8,64}$"


def get_conn() -> Iterator[sqlite3.Connection]:
    """One database connection per request, always closed afterwards."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def get_session_id(
    x_session_id: Annotated[str, Header(pattern=SESSION_ID_PATTERN)],
) -> str:
    """Read and validate the X-Session-Id header."""
    return x_session_id


Conn = Annotated[sqlite3.Connection, Depends(get_conn)]
SessionId = Annotated[str, Depends(get_session_id)]