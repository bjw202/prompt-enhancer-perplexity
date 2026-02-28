"""Database connection, schema creation, and initialization for the storage layer.

Uses SQLite with WAL mode and foreign key enforcement.
Auto-seeds version 0 from docs/prompt.md on first initialization.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

# Schema version stored in user_version PRAGMA
_SCHEMA_VERSION = 1

# SQL for the failures table CHECK constraint - kept short to fit within line limit
_FAILURE_REASON_CHECK = (
    "('guardian_reject', 'ab_loss', 'human_reject', 'near_miss', 'duplicate')"
)


def init_db(
    conn: sqlite3.Connection,
    prompt_path: Path | None = None,
) -> None:
    """Initialize the database schema and optionally auto-seed from prompt file.

    Creates all 4 tables if they do not exist, enables WAL mode and foreign keys,
    creates performance indexes, and seeds version 0 from prompt_path when provided
    and no versions exist yet.

    Args:
        conn: An open SQLite connection. The connection is modified in-place.
        prompt_path: Path to the seed prompt Markdown file. If provided and no
            prompt versions exist, reads the file and inserts version 0 as champion.
            Raises FileNotFoundError if the path does not exist.

    Raises:
        FileNotFoundError: When prompt_path is provided but does not exist.
    """
    # Enable WAL journal mode for better concurrent read performance
    conn.execute("PRAGMA journal_mode=WAL")

    # Enable foreign key enforcement (disabled by default in SQLite)
    conn.execute("PRAGMA foreign_keys=ON")

    # Set schema version marker
    conn.execute(f"PRAGMA user_version={_SCHEMA_VERSION}")

    # Create tables
    _create_tables(conn)

    # Create performance indexes
    _create_indexes(conn)

    conn.commit()

    # Auto-seed from prompt file if provided
    if prompt_path is not None:
        _auto_seed(conn, prompt_path)


def _create_tables(conn: sqlite3.Connection) -> None:
    """Create all 4 tables with IF NOT EXISTS guards."""
    conn.executescript(f"""
        CREATE TABLE IF NOT EXISTS prompt_versions (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            version         INTEGER NOT NULL UNIQUE,
            prompt_text     TEXT NOT NULL,
            change_log      TEXT,
            parent_version  INTEGER REFERENCES prompt_versions(id),
            overall_score   REAL,
            is_champion     INTEGER NOT NULL DEFAULT 0,
            char_count      INTEGER NOT NULL,
            created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS evaluations (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            prompt_version_id   INTEGER NOT NULL REFERENCES prompt_versions(id),
            stock_name          TEXT NOT NULL,
            analysis_output     TEXT NOT NULL,
            scores              TEXT NOT NULL,
            overall_score       REAL NOT NULL,
            critique_text       TEXT,
            evaluated_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS failures (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            prompt_version_id   INTEGER REFERENCES prompt_versions(id),
            change_description  TEXT NOT NULL,
            failure_reason      TEXT NOT NULL CHECK(
                failure_reason IN {_FAILURE_REASON_CHECK}
            ),
            iteration           INTEGER NOT NULL,
            details             TEXT,
            created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS ab_results (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            current_version_id  INTEGER NOT NULL REFERENCES prompt_versions(id),
            new_version_id      INTEGER NOT NULL REFERENCES prompt_versions(id),
            winner              TEXT NOT NULL CHECK(winner IN ('current', 'new')),
            current_score       REAL NOT NULL,
            new_score           REAL NOT NULL,
            margin              REAL NOT NULL,
            dimension_scores    TEXT NOT NULL,
            reasoning           TEXT,
            position_a_was      TEXT NOT NULL CHECK(position_a_was IN ('current', 'new')),
            tested_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)


def _create_indexes(conn: sqlite3.Connection) -> None:
    """Create performance indexes on frequently queried columns."""
    conn.executescript("""
        CREATE INDEX IF NOT EXISTS idx_prompt_versions_version
            ON prompt_versions(version);

        CREATE INDEX IF NOT EXISTS idx_evaluations_stock_name
            ON evaluations(stock_name);

        CREATE INDEX IF NOT EXISTS idx_evaluations_overall_score
            ON evaluations(overall_score);

        CREATE INDEX IF NOT EXISTS idx_failures_prompt_version_id
            ON failures(prompt_version_id);
    """)


def _auto_seed(conn: sqlite3.Connection, prompt_path: Path) -> None:
    """Seed version 0 from the prompt file if no versions exist.

    Args:
        conn: An open, initialized SQLite connection.
        prompt_path: Path to the Markdown prompt file to seed from.

    Raises:
        FileNotFoundError: If prompt_path does not exist.
    """
    if not prompt_path.exists():
        msg = (
            f"Seed prompt file not found: {prompt_path}. "
            "Create the file or pass prompt_path=None to skip seeding."
        )
        raise FileNotFoundError(msg)

    # Check if any versions already exist - skip seeding if so
    row = conn.execute("SELECT COUNT(*) FROM prompt_versions").fetchone()
    if row[0] > 0:
        return

    prompt_text = prompt_path.read_text(encoding="utf-8")
    change_log: list[dict[str, Any]] = [
        {
            "change": "Initial seed from prompt.md",
            "reason": "Baseline prompt for optimization",
        }
    ]

    # Insert columns explicitly to stay within line length limit
    insert_sql = (
        "INSERT INTO prompt_versions "
        "(version, prompt_text, change_log, parent_version, "
        "overall_score, is_champion, char_count) "
        "VALUES (?, ?, ?, NULL, NULL, 1, ?)"
    )
    conn.execute(
        insert_sql,
        (0, prompt_text, json.dumps(change_log, ensure_ascii=False), len(prompt_text)),
    )
    conn.commit()
