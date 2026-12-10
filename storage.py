"""Session-scoped SQLite persistence for SignalDesk AI.

The workspace identifier isolates browser sessions. On hosted platforms the
local database file may be reset when the app container is rebuilt; use a
managed database for production-grade durability.
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any


def _database_path() -> str:
    """Resolve configured paths consistently, including a leading home marker."""
    configured = os.environ.get("SIGNALDESK_DB_PATH", "signaldesk_data.sqlite3").strip()
    if not configured:
        raise ValueError("SIGNALDESK_DB_PATH cannot be empty.")
    if configured == ":memory:":
        return configured
    return str(Path(configured).expanduser().resolve())


def _connect() -> sqlite3.Connection:
    path = _database_path()
    if path == ":memory:":
        raise ValueError(
            "A per-connection in-memory database is not supported; use a temporary SQLite file for tests."
        )
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def init_storage() -> None:
    """Create the small key/value table if it does not already exist."""
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS workspace_state (
                workspace_id TEXT NOT NULL,
                state_key TEXT NOT NULL,
                payload TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (workspace_id, state_key)
            )
            """
        )


def load_state(workspace_id: str, state_key: str, default: Any = None) -> Any:
    """Load a JSON value for one workspace; return default when absent/corrupt."""
    init_storage()
    with _connect() as connection:
        row = connection.execute(
            "SELECT payload FROM workspace_state WHERE workspace_id=? AND state_key=?",
            (workspace_id, state_key),
        ).fetchone()
    if row is None:
        return default
    try:
        return json.loads(row[0])
    except (TypeError, json.JSONDecodeError):
        return default


def save_state(workspace_id: str, state_key: str, value: Any) -> None:
    """Atomically upsert JSON-serializable workspace state."""
    init_storage()
    payload = json.dumps(value, ensure_ascii=False, allow_nan=False, default=str)
    with _connect() as connection:
        connection.execute(
            """
            INSERT INTO workspace_state (workspace_id, state_key, payload, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(workspace_id, state_key)
            DO UPDATE SET payload=excluded.payload, updated_at=CURRENT_TIMESTAMP
            """,
            (workspace_id, state_key, payload),
        )


def delete_state(workspace_id: str, state_key: str) -> None:
    """Delete one saved state key for a workspace."""
    init_storage()
    with _connect() as connection:
        connection.execute(
            "DELETE FROM workspace_state WHERE workspace_id=? AND state_key=?",
            (workspace_id, state_key),
        )
