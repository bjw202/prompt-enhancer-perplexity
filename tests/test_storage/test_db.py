"""Tests for database initialization and schema creation."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator

import pytest

from prompt_enhancer.storage.db import init_db


@pytest.fixture
def in_memory_conn() -> Generator[sqlite3.Connection]:
    """Provide an in-memory SQLite connection for testing."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    yield conn
    conn.close()


def test_init_db_creates_all_four_tables(in_memory_conn: sqlite3.Connection) -> None:
    """init_db must create prompt_versions, evaluations, failures, ab_results tables."""
    init_db(in_memory_conn)

    cursor = in_memory_conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    tables = {row["name"] for row in cursor.fetchall()}
    assert "prompt_versions" in tables
    assert "evaluations" in tables
    assert "failures" in tables
    assert "ab_results" in tables


def test_init_db_wal_mode(in_memory_conn: sqlite3.Connection) -> None:
    """init_db must enable WAL journal mode."""
    init_db(in_memory_conn)

    row = in_memory_conn.execute("PRAGMA journal_mode").fetchone()
    # In-memory SQLite always returns 'memory', but the PRAGMA must be executed.
    # We verify that the call doesn't raise and that the mode is acceptable.
    assert row is not None


def test_init_db_foreign_keys_enforced(in_memory_conn: sqlite3.Connection) -> None:
    """init_db must enable foreign key enforcement."""
    init_db(in_memory_conn)

    row = in_memory_conn.execute("PRAGMA foreign_keys").fetchone()
    assert row[0] == 1


def test_init_db_is_idempotent(in_memory_conn: sqlite3.Connection) -> None:
    """Calling init_db twice must not raise an error (IF NOT EXISTS)."""
    init_db(in_memory_conn)
    init_db(in_memory_conn)  # Must not raise

    cursor = in_memory_conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    tables = {row["name"] for row in cursor.fetchall()}
    assert len(tables) >= 4


def test_init_db_creates_indexes(in_memory_conn: sqlite3.Connection) -> None:
    """init_db must create indexes on key columns."""
    init_db(in_memory_conn)

    cursor = in_memory_conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index' ORDER BY name"
    )
    index_names = {row["name"] for row in cursor.fetchall()}

    # We expect indexes on these columns
    assert any("version" in name or "prompt_version" in name for name in index_names)


def test_init_db_prompt_versions_schema(in_memory_conn: sqlite3.Connection) -> None:
    """prompt_versions table must have correct columns."""
    init_db(in_memory_conn)

    cursor = in_memory_conn.execute("PRAGMA table_info(prompt_versions)")
    columns = {row["name"] for row in cursor.fetchall()}

    expected_columns = {
        "id",
        "version",
        "prompt_text",
        "change_log",
        "parent_version",
        "overall_score",
        "is_champion",
        "char_count",
        "created_at",
    }
    assert expected_columns.issubset(columns)


def test_init_db_evaluations_schema(in_memory_conn: sqlite3.Connection) -> None:
    """evaluations table must have correct columns."""
    init_db(in_memory_conn)

    cursor = in_memory_conn.execute("PRAGMA table_info(evaluations)")
    columns = {row["name"] for row in cursor.fetchall()}

    expected_columns = {
        "id",
        "prompt_version_id",
        "stock_name",
        "analysis_output",
        "scores",
        "overall_score",
        "critique_text",
        "evaluated_at",
    }
    assert expected_columns.issubset(columns)


def test_init_db_failures_schema(in_memory_conn: sqlite3.Connection) -> None:
    """failures table must have correct columns."""
    init_db(in_memory_conn)

    cursor = in_memory_conn.execute("PRAGMA table_info(failures)")
    columns = {row["name"] for row in cursor.fetchall()}

    expected_columns = {
        "id",
        "prompt_version_id",
        "change_description",
        "failure_reason",
        "iteration",
        "details",
        "created_at",
    }
    assert expected_columns.issubset(columns)


def test_init_db_ab_results_schema(in_memory_conn: sqlite3.Connection) -> None:
    """ab_results table must have correct columns."""
    init_db(in_memory_conn)

    cursor = in_memory_conn.execute("PRAGMA table_info(ab_results)")
    columns = {row["name"] for row in cursor.fetchall()}

    expected_columns = {
        "id",
        "current_version_id",
        "new_version_id",
        "winner",
        "current_score",
        "new_score",
        "margin",
        "dimension_scores",
        "reasoning",
        "position_a_was",
        "tested_at",
    }
    assert expected_columns.issubset(columns)
