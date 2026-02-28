"""Tests for evaluation CRUD operations."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator

import pytest

from prompt_enhancer.storage.db import init_db
from prompt_enhancer.storage.evaluation_store import (
    get_evaluations_for_version,
    get_latest_evaluation,
    save_evaluation,
)
from prompt_enhancer.storage.prompt_store import save_prompt_version


@pytest.fixture
def db_conn() -> Generator[sqlite3.Connection]:
    """Provide an initialized in-memory SQLite connection with one prompt version."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    init_db(conn)
    # Create a prompt version to satisfy FK constraint
    save_prompt_version(
        conn=conn,
        version=1,
        prompt_text="Test prompt for evaluation.",
        change_log=None,
        parent_version=None,
        score=None,
    )
    yield conn
    conn.close()


def test_save_and_get_evaluation_round_trip(db_conn: sqlite3.Connection) -> None:
    """save_evaluation then get_evaluations_for_version must return stored data."""
    scores = {
        "data_freshness": 8,
        "source_quality": 7,
        "quantitative_rigor": 9,
    }
    row_id = save_evaluation(
        conn=db_conn,
        prompt_version_id=1,
        stock_name="AAPL",
        analysis_output="Apple stock analysis output...",
        scores=scores,
        overall_score=82.5,
        critique_text="Solid analysis with good data.",
    )

    assert row_id == 1

    evals = get_evaluations_for_version(db_conn, 1)
    assert len(evals) == 1

    ev = evals[0]
    assert ev["stock_name"] == "AAPL"
    assert ev["analysis_output"] == "Apple stock analysis output..."
    assert ev["overall_score"] == 82.5
    assert ev["critique_text"] == "Solid analysis with good data."
    # scores must be deserialized from JSON
    assert isinstance(ev["scores"], dict)
    assert ev["scores"]["data_freshness"] == 8


def test_save_evaluation_without_critique(db_conn: sqlite3.Connection) -> None:
    """save_evaluation must work when critique_text is None."""
    row_id = save_evaluation(
        conn=db_conn,
        prompt_version_id=1,
        stock_name="TSLA",
        analysis_output="Tesla stock analysis.",
        scores={"data_freshness": 5},
        overall_score=50.0,
        critique_text=None,
    )
    assert row_id == 1

    evals = get_evaluations_for_version(db_conn, 1)
    assert evals[0]["critique_text"] is None


def test_get_evaluations_for_version_empty(db_conn: sqlite3.Connection) -> None:
    """get_evaluations_for_version must return empty list when no evaluations exist."""
    result = get_evaluations_for_version(db_conn, 1)
    assert result == []


def test_get_latest_evaluation_returns_most_recent(db_conn: sqlite3.Connection) -> None:
    """get_latest_evaluation must return the last saved evaluation for a version."""
    save_evaluation(
        conn=db_conn,
        prompt_version_id=1,
        stock_name="AAPL",
        analysis_output="First evaluation.",
        scores={"data_freshness": 5},
        overall_score=50.0,
        critique_text=None,
    )
    save_evaluation(
        conn=db_conn,
        prompt_version_id=1,
        stock_name="AAPL",
        analysis_output="Second evaluation.",
        scores={"data_freshness": 8},
        overall_score=80.0,
        critique_text="Improved.",
    )

    latest = get_latest_evaluation(db_conn, 1)
    assert latest is not None
    assert latest["analysis_output"] == "Second evaluation."
    assert latest["overall_score"] == 80.0


def test_get_latest_evaluation_returns_none_when_empty(db_conn: sqlite3.Connection) -> None:
    """get_latest_evaluation must return None when no evaluations exist for version."""
    result = get_latest_evaluation(db_conn, 1)
    assert result is None


def test_get_evaluations_for_version_multiple(db_conn: sqlite3.Connection) -> None:
    """get_evaluations_for_version must return all evaluations for a version."""
    for i in range(3):
        save_evaluation(
            conn=db_conn,
            prompt_version_id=1,
            stock_name=f"STOCK{i}",
            analysis_output=f"Analysis {i}",
            scores={"data_freshness": i + 1},
            overall_score=float((i + 1) * 20),
            critique_text=None,
        )

    evals = get_evaluations_for_version(db_conn, 1)
    assert len(evals) == 3
