"""Turso (SQLite in the cloud), used like a sqlite3 connection.

The driver works almost like sqlite3, but it talks to a server over HTTP. This class covers the differences, so the
rest of the app does not need to know which database it uses:

- Turso drops a connection after about 10 idle seconds. Tailoring waits longer than that for Gemini before it saves,
  so an idle connection is replaced with a new one before it is used again.
- Errors become the sqlite3 errors that the rest of the app already handles.
"""

import socket
import sqlite3
import time
from collections.abc import Callable, Sequence
from typing import Any

import turso_serverless

# Well below Turso's limit of about 10 seconds.
MAX_IDLE_S = 5
# The driver has no time limit of its own, so a stuck connection would block a request forever.
NETWORK_TIMEOUT_S = 15


class TursoConnection:
    """The parts of sqlite3.Connection that this app uses. Connects on first use."""

    def __init__(self, url: str, auth_token: str, clock: Callable[[], float] = time.monotonic):
        self._url = url
        self._auth_token = auth_token
        self._clock = clock
        self._conn: turso_serverless.Connection | None = None
        self._last_used = 0.0
        # The only way to give this driver a time limit. It applies to every new socket that does not set its own.
        socket.setdefaulttimeout(NETWORK_TIMEOUT_S)

    def execute(self, sql: str, parameters: Sequence[Any] = ()) -> turso_serverless.Cursor:
        return self._run(lambda conn: conn.execute(sql, parameters))

    def executescript(self, script: str) -> None:
        self._run(lambda conn: conn.executescript(script))

    def commit(self) -> None:
        if self._conn is not None:
            self._run(lambda conn: conn.commit())

    def rollback(self) -> None:
        if self._conn is not None:
            self._run(lambda conn: conn.rollback())

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()  # the driver ignores errors here
            self._conn = None

    def __enter__(self) -> "TursoConnection":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        """Like sqlite3: `with conn:` is one transaction, saved at the end or undone after an error."""
        if exc_type is None:
            self.commit()
            return
        try:
            self.rollback()
        except sqlite3.Error:
            pass  # Turso undoes an unfinished transaction by itself. The first error is the one worth reporting.

    def _run(self, action: Callable[[turso_serverless.Connection], Any]) -> Any:
        try:
            return action(self._ready())
        except turso_serverless.IntegrityError as error:
            raise sqlite3.IntegrityError(str(error)) from error
        except (turso_serverless.Error, OSError) as error:
            raise sqlite3.OperationalError(str(error)) from error
        finally:
            self._last_used = self._clock()

    def _ready(self) -> turso_serverless.Connection:
        """The open connection, or a new one if there is none or it was idle too long."""
        if self._conn is not None:
            is_idle = self._clock() - self._last_used > MAX_IDLE_S
            # Never swap in the middle of a transaction: that would silently lose its first half.
            if not is_idle or self._conn.in_transaction:
                return self._conn
            self.close()
        conn = turso_serverless.connect(self._url, auth_token=self._auth_token or None)
        conn.row_factory = turso_serverless.Row
        conn.execute("PRAGMA foreign_keys = ON")
        self._conn = conn
        return conn
