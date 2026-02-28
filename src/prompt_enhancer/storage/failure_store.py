"""Failure record CRUD operations for the storage layer.

All functions accept an open sqlite3.Connection as their first argument.
Callers are responsible for connection lifecycle management.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from typing import Literal

from prompt_enhancer.state import FailureRecord

# Valid failure reason values matching the CHECK constraint in the failures table
FailureReason = Literal["guardian_reject", "ab_loss", "human_reject", "near_miss", "duplicate"]


def _row_to_failure_record(row: sqlite3.Row) -> FailureRecord:
    """Convert a sqlite3.Row from failures to a FailureRecord model.

    Args:
        row: A row from the failures table.

    Returns:
        A populated FailureRecord Pydantic model.
    """
    created_at: datetime = datetime.now(tz=UTC)
    raw_ts = row["created_at"]
    if raw_ts is not None:
        if isinstance(raw_ts, str):
            created_at = datetime.fromisoformat(raw_ts)
        elif isinstance(raw_ts, datetime):
            created_at = raw_ts

    return FailureRecord(
        change_description=row["change_description"],
        failure_reason=row["failure_reason"],
        iteration=row["iteration"],
        details=row["details"],
        created_at=created_at,
    )


def save_failure(
    conn: sqlite3.Connection,
    prompt_version_id: int | None,
    change_description: str,
    failure_reason: FailureReason,
    iteration: int,
    details: str | None,
) -> int:
    """Insert a new failure record and return its row ID.

    Args:
        conn: An open SQLite connection.
        prompt_version_id: Optional FK reference to prompt_versions.id. May be None
            for failures not associated with a specific version.
        change_description: Description of the change that failed.
        failure_reason: Reason for failure; must be one of the CHECK-constrained values.
        iteration: Which optimization iteration this occurred in.
        details: Optional additional context text.

    Returns:
        The integer primary key (rowid) of the newly inserted row.

    Raises:
        sqlite3.IntegrityError: When failure_reason is not a valid value.
    """
    cursor = conn.execute(
        """
        INSERT INTO failures
            (prompt_version_id, change_description, failure_reason, iteration, details)
        VALUES (?, ?, ?, ?, ?)
        """,
        (prompt_version_id, change_description, failure_reason, iteration, details),
    )
    conn.commit()
    return cursor.lastrowid  # type: ignore[return-value]


def load_failure_history(
    conn: sqlite3.Connection,
    limit: int = 20,
) -> list[FailureRecord]:
    """Load recent failure records, most recent first.

    Args:
        conn: An open SQLite connection.
        limit: Maximum number of records to return. Defaults to 20.

    Returns:
        A list of FailureRecord models ordered by insertion time descending.
    """
    rows = conn.execute(
        "SELECT * FROM failures ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()

    return [_row_to_failure_record(row) for row in rows]


def get_failures_for_version(
    conn: sqlite3.Connection,
    prompt_version_id: int,
) -> list[FailureRecord]:
    """Retrieve all failure records for a specific prompt version.

    Args:
        conn: An open SQLite connection.
        prompt_version_id: The prompt_versions.id to filter failures by.

    Returns:
        A list of FailureRecord models for the specified version.
    """
    rows = conn.execute(
        "SELECT * FROM failures WHERE prompt_version_id = ? ORDER BY id ASC",
        (prompt_version_id,),
    ).fetchall()

    return [_row_to_failure_record(row) for row in rows]
