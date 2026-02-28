"""Prompt version CRUD operations for the storage layer.

All functions accept an open sqlite3.Connection as their first argument.
Callers are responsible for connection lifecycle management.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Any

from prompt_enhancer.state import PromptVersion


def _row_to_prompt_version(row: sqlite3.Row) -> PromptVersion:
    """Convert a sqlite3.Row from prompt_versions to a PromptVersion model.

    Args:
        row: A row from the prompt_versions table.

    Returns:
        A populated PromptVersion Pydantic model.
    """
    change_log: list[dict[str, Any]] | None = None
    if row["change_log"] is not None:
        raw = json.loads(row["change_log"])
        change_log = raw if isinstance(raw, list) else None

    created_at: datetime | None = None
    if row["created_at"] is not None:
        raw_ts = row["created_at"]
        if isinstance(raw_ts, str):
            created_at = datetime.fromisoformat(raw_ts)
        elif isinstance(raw_ts, datetime):
            created_at = raw_ts

    return PromptVersion(
        id=row["id"],
        version=row["version"],
        prompt_text=row["prompt_text"],
        change_log=change_log,
        parent_version=row["parent_version"],
        overall_score=row["overall_score"],
        is_champion=bool(row["is_champion"]),
        char_count=row["char_count"],
        created_at=created_at,
    )


def save_prompt_version(
    conn: sqlite3.Connection,
    version: int,
    prompt_text: str,
    change_log: list[dict[str, Any]] | None,
    parent_version: int | None,
    score: float | None,
) -> int:
    """Insert a new prompt version record and return its row ID.

    Args:
        conn: An open SQLite connection.
        version: Version number (must be unique).
        prompt_text: Full prompt content.
        change_log: List of change dictionaries; serialized as JSON. May be None.
        parent_version: Parent version number (references prompt_versions.version).
            May be None for root versions.
        score: Overall evaluation score [0-100]. May be None if not yet evaluated.

    Returns:
        The integer primary key (rowid) of the newly inserted row.
    """
    change_log_json: str | None = None
    if change_log is not None:
        change_log_json = json.dumps(change_log, ensure_ascii=False)

    char_count = len(prompt_text)

    cursor = conn.execute(
        """
        INSERT INTO prompt_versions
            (version, prompt_text, change_log, parent_version, overall_score, char_count)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (version, prompt_text, change_log_json, parent_version, score, char_count),
    )
    conn.commit()
    return cursor.lastrowid  # type: ignore[return-value]


def get_prompt_version(conn: sqlite3.Connection, version: int) -> PromptVersion | None:
    """Retrieve a prompt version by its version number.

    Args:
        conn: An open SQLite connection.
        version: The version number to look up.

    Returns:
        A PromptVersion model if found, or None.
    """
    row = conn.execute(
        "SELECT * FROM prompt_versions WHERE version = ?", (version,)
    ).fetchone()

    if row is None:
        return None

    return _row_to_prompt_version(row)


def get_champion_version(conn: sqlite3.Connection) -> PromptVersion:
    """Retrieve the current champion prompt version.

    Args:
        conn: An open SQLite connection.

    Returns:
        The PromptVersion marked as champion.

    Raises:
        ValueError: When no champion version exists in the database.
    """
    row = conn.execute(
        "SELECT * FROM prompt_versions WHERE is_champion = 1 LIMIT 1"
    ).fetchone()

    if row is None:
        msg = (
            "No champion version found. "
            "Ensure the database is seeded with at least one prompt version."
        )
        raise ValueError(msg)

    return _row_to_prompt_version(row)


def promote_version(conn: sqlite3.Connection, version: int) -> None:
    """Promote a version to champion, demoting all others.

    Sets is_champion = 1 for the target version and is_champion = 0
    for all other versions atomically.

    Args:
        conn: An open SQLite connection.
        version: The version number to promote as champion.
    """
    conn.execute("UPDATE prompt_versions SET is_champion = 0")
    conn.execute(
        "UPDATE prompt_versions SET is_champion = 1 WHERE version = ?", (version,)
    )
    conn.commit()


def list_versions(
    conn: sqlite3.Connection,
    limit: int | None = None,
) -> list[PromptVersion]:
    """List prompt versions in reverse chronological (insertion) order.

    Args:
        conn: An open SQLite connection.
        limit: Maximum number of versions to return. Returns all if None.

    Returns:
        A list of PromptVersion models ordered by version descending (most recent first).
    """
    if limit is not None:
        rows = conn.execute(
            "SELECT * FROM prompt_versions ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM prompt_versions ORDER BY id DESC"
        ).fetchall()

    return [_row_to_prompt_version(row) for row in rows]
