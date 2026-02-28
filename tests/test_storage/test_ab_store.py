"""Tests for A/B result CRUD operations."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator

import pytest

from prompt_enhancer.storage.ab_store import get_ab_results, save_ab_result
from prompt_enhancer.storage.db import init_db
from prompt_enhancer.storage.prompt_store import save_prompt_version


@pytest.fixture
def db_conn() -> Generator[sqlite3.Connection]:
    """Provide an initialized in-memory SQLite connection with two prompt versions."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    init_db(conn)
    # Create two prompt versions to satisfy FK constraints
    save_prompt_version(
        conn=conn,
        version=1,
        prompt_text="Current prompt.",
        change_log=None,
        parent_version=None,
        score=65.0,
    )
    save_prompt_version(
        conn=conn,
        version=2,
        prompt_text="New candidate prompt.",
        change_log=None,
        parent_version=1,
        score=72.0,
    )
    yield conn
    conn.close()


def test_save_and_get_ab_result_round_trip(db_conn: sqlite3.Connection) -> None:
    """save_ab_result then get_ab_results must return stored data."""
    dimension_scores = {
        "data_freshness": {"current": 7, "new": 8},
        "source_quality": {"current": 6, "new": 7},
    }
    row_id = save_ab_result(
        conn=db_conn,
        current_version_id=1,
        new_version_id=2,
        winner="new",
        current_score=65.0,
        new_score=72.0,
        margin=7.0,
        dimension_scores=dimension_scores,
        reasoning="New prompt shows improvement.",
        position_a_was="current",
    )

    assert row_id == 1

    results = get_ab_results(db_conn)
    assert len(results) == 1

    result = results[0]
    assert result["winner"] == "new"
    assert result["current_score"] == 65.0
    assert result["new_score"] == 72.0
    assert result["margin"] == 7.0
    assert result["reasoning"] == "New prompt shows improvement."
    assert result["position_a_was"] == "current"
    # dimension_scores must be deserialized from JSON
    assert isinstance(result["dimension_scores"], dict)
    assert result["dimension_scores"]["data_freshness"]["current"] == 7


def test_save_ab_result_with_current_winner(db_conn: sqlite3.Connection) -> None:
    """save_ab_result must work when winner is 'current'."""
    row_id = save_ab_result(
        conn=db_conn,
        current_version_id=1,
        new_version_id=2,
        winner="current",
        current_score=75.0,
        new_score=65.0,
        margin=-10.0,
        dimension_scores={},
        reasoning="Current prompt held its lead.",
        position_a_was="new",
    )
    assert row_id == 1

    results = get_ab_results(db_conn)
    assert results[0]["winner"] == "current"
    assert results[0]["position_a_was"] == "new"


def test_save_ab_result_invalid_winner_raises(db_conn: sqlite3.Connection) -> None:
    """save_ab_result must raise error for invalid winner value (CHECK constraint)."""
    with pytest.raises(Exception):  # sqlite3.IntegrityError
        save_ab_result(
            conn=db_conn,
            current_version_id=1,
            new_version_id=2,
            winner="tie",  # type: ignore[arg-type]
            current_score=70.0,
            new_score=70.0,
            margin=0.0,
            dimension_scores={},
            reasoning=None,
            position_a_was="current",
        )


def test_save_ab_result_invalid_position_raises(db_conn: sqlite3.Connection) -> None:
    """save_ab_result must raise error for invalid position_a_was (CHECK constraint)."""
    with pytest.raises(Exception):  # sqlite3.IntegrityError
        save_ab_result(
            conn=db_conn,
            current_version_id=1,
            new_version_id=2,
            winner="current",
            current_score=70.0,
            new_score=65.0,
            margin=-5.0,
            dimension_scores={},
            reasoning=None,
            position_a_was="both",  # type: ignore[arg-type]
        )


def test_get_ab_results_limit(db_conn: sqlite3.Connection) -> None:
    """get_ab_results must respect the limit parameter."""
    for i in range(5):
        save_ab_result(
            conn=db_conn,
            current_version_id=1,
            new_version_id=2,
            winner="new",
            current_score=65.0,
            new_score=70.0 + i,
            margin=5.0 + i,
            dimension_scores={},
            reasoning=f"Test {i}",
            position_a_was="current",
        )

    results = get_ab_results(db_conn, limit=3)
    assert len(results) == 3


def test_get_ab_results_empty(db_conn: sqlite3.Connection) -> None:
    """get_ab_results must return empty list when no A/B results exist."""
    results = get_ab_results(db_conn)
    assert results == []


def test_save_ab_result_without_reasoning(db_conn: sqlite3.Connection) -> None:
    """save_ab_result must work when reasoning is None."""
    row_id = save_ab_result(
        conn=db_conn,
        current_version_id=1,
        new_version_id=2,
        winner="new",
        current_score=65.0,
        new_score=72.0,
        margin=7.0,
        dimension_scores={"overall": {"current": 6, "new": 7}},
        reasoning=None,
        position_a_was="current",
    )
    assert row_id == 1

    results = get_ab_results(db_conn)
    assert results[0]["reasoning"] is None


def test_foreign_key_violation_evaluations(db_conn: sqlite3.Connection) -> None:
    """Inserting an evaluation with a non-existent prompt_version_id must raise error."""
    from prompt_enhancer.storage.evaluation_store import save_evaluation

    with pytest.raises(Exception):  # sqlite3.IntegrityError
        save_evaluation(
            conn=db_conn,
            prompt_version_id=9999,  # Does not exist
            stock_name="AAPL",
            analysis_output="Some output.",
            scores={"data_freshness": 5},
            overall_score=50.0,
            critique_text=None,
        )
