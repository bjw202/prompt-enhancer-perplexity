"""Tests for failure record CRUD operations."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator

import pytest

from prompt_enhancer.state import FailureRecord
from prompt_enhancer.storage.db import init_db
from prompt_enhancer.storage.failure_store import (
    get_failures_for_version,
    load_failure_history,
    save_failure,
)
from prompt_enhancer.storage.prompt_store import save_prompt_version


@pytest.fixture
def db_conn() -> Generator[sqlite3.Connection]:
    """Provide an initialized in-memory SQLite connection with one prompt version."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    init_db(conn)
    save_prompt_version(
        conn=conn,
        version=1,
        prompt_text="Test prompt.",
        change_log=None,
        parent_version=None,
        score=None,
    )
    yield conn
    conn.close()


def test_save_failure_with_valid_reason(db_conn: sqlite3.Connection) -> None:
    """save_failure must succeed for all valid failure_reason values."""
    valid_reasons = ["guardian_reject", "ab_loss", "human_reject", "near_miss", "duplicate"]

    for i, reason in enumerate(valid_reasons):
        row_id = save_failure(
            conn=db_conn,
            prompt_version_id=1,
            change_description=f"Change {i}",
            failure_reason=reason,  # type: ignore[arg-type]
            iteration=i,
            details=f"Details for {reason}",
        )
        assert row_id > 0


def test_save_failure_with_invalid_reason_raises(db_conn: sqlite3.Connection) -> None:
    """save_failure must raise an error for invalid failure_reason (CHECK constraint)."""
    with pytest.raises(Exception):  # sqlite3.IntegrityError
        save_failure(
            conn=db_conn,
            prompt_version_id=1,
            change_description="Bad reason test",
            failure_reason="invalid_reason",  # type: ignore[arg-type]
            iteration=1,
            details=None,
        )


def test_save_failure_without_details(db_conn: sqlite3.Connection) -> None:
    """save_failure must work when details is None."""
    row_id = save_failure(
        conn=db_conn,
        prompt_version_id=1,
        change_description="No details change",
        failure_reason="ab_loss",
        iteration=0,
        details=None,
    )
    assert row_id == 1

    records = get_failures_for_version(db_conn, 1)
    assert records[0].details is None


def test_load_failure_history_most_recent_first(db_conn: sqlite3.Connection) -> None:
    """load_failure_history must return records with most recent first."""
    for i in range(5):
        save_failure(
            conn=db_conn,
            prompt_version_id=1,
            change_description=f"Change {i}",
            failure_reason="ab_loss",
            iteration=i,
            details=None,
        )

    history = load_failure_history(db_conn)
    # Records should be in reverse insertion order (most recent first)
    assert len(history) == 5
    assert history[0].iteration == 4
    assert history[-1].iteration == 0


def test_load_failure_history_limit(db_conn: sqlite3.Connection) -> None:
    """load_failure_history must respect the limit parameter."""
    for i in range(10):
        save_failure(
            conn=db_conn,
            prompt_version_id=1,
            change_description=f"Change {i}",
            failure_reason="guardian_reject",
            iteration=i,
            details=None,
        )

    history = load_failure_history(db_conn, limit=5)
    assert len(history) == 5


def test_load_failure_history_default_limit(db_conn: sqlite3.Connection) -> None:
    """load_failure_history default limit must be 20."""
    for i in range(25):
        save_failure(
            conn=db_conn,
            prompt_version_id=1,
            change_description=f"Change {i}",
            failure_reason="near_miss",
            iteration=i,
            details=None,
        )

    history = load_failure_history(db_conn)
    assert len(history) == 20


def test_load_failure_history_returns_failure_records(db_conn: sqlite3.Connection) -> None:
    """load_failure_history must return FailureRecord instances."""
    save_failure(
        conn=db_conn,
        prompt_version_id=1,
        change_description="Test change",
        failure_reason="human_reject",
        iteration=1,
        details="Human said no.",
    )

    history = load_failure_history(db_conn)
    assert len(history) == 1
    record = history[0]
    assert isinstance(record, FailureRecord)
    assert record.change_description == "Test change"
    assert record.failure_reason == "human_reject"
    assert record.iteration == 1
    assert record.details == "Human said no."


def test_get_failures_for_version(db_conn: sqlite3.Connection) -> None:
    """get_failures_for_version must return only failures for the specified version."""
    # Create a second prompt version
    save_prompt_version(
        conn=db_conn,
        version=2,
        prompt_text="v2 prompt.",
        change_log=None,
        parent_version=None,
        score=None,
    )

    save_failure(
        conn=db_conn,
        prompt_version_id=1,
        change_description="Failure for v1",
        failure_reason="ab_loss",
        iteration=0,
        details=None,
    )
    save_failure(
        conn=db_conn,
        prompt_version_id=2,
        change_description="Failure for v2",
        failure_reason="guardian_reject",
        iteration=1,
        details=None,
    )

    v1_failures = get_failures_for_version(db_conn, 1)
    assert len(v1_failures) == 1
    assert v1_failures[0].change_description == "Failure for v1"

    v2_failures = get_failures_for_version(db_conn, 2)
    assert len(v2_failures) == 1
    assert v2_failures[0].change_description == "Failure for v2"


def test_get_failures_for_version_empty(db_conn: sqlite3.Connection) -> None:
    """get_failures_for_version must return empty list when no failures exist."""
    result = get_failures_for_version(db_conn, 1)
    assert result == []


def test_save_failure_with_null_version_id(db_conn: sqlite3.Connection) -> None:
    """save_failure must work when prompt_version_id is None (nullable FK)."""
    row_id = save_failure(
        conn=db_conn,
        prompt_version_id=None,
        change_description="Orphan failure",
        failure_reason="duplicate",
        iteration=0,
        details=None,
    )
    assert row_id == 1
