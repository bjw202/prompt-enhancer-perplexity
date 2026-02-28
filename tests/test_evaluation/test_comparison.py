"""Tests for the A/B comparison module - RED phase specification tests."""

from __future__ import annotations

import pytest

from prompt_enhancer.evaluation.comparison import (
    aggregate_double_run,
    check_promotion_criteria,
    prepare_ab_inputs,
)
from prompt_enhancer.state import ABResult

# ---------------------------------------------------------------------------
# Test 27: prepare_ab_inputs returns correct structure
# ---------------------------------------------------------------------------


def test_prepare_ab_inputs():
    """prepare_ab_inputs must return prompt_a, prompt_b, stock_name,
    and anonymized labels without version info."""
    current = "Current prompt content for stock analysis."
    new = "New improved prompt content for stock analysis."
    stock = "SAMSUNG"

    result = prepare_ab_inputs(current, new, stock)

    # Must return a dict with the required keys
    assert "prompt_a" in result
    assert "prompt_b" in result
    assert "stock_name" in result
    assert "prompt_a_label" in result
    assert "prompt_b_label" in result

    # Stock name must be present
    assert result["stock_name"] == stock

    # Anonymized labels (no version numbers)
    assert result["prompt_a_label"] == "Prompt A"
    assert result["prompt_b_label"] == "Prompt B"

    # First run: current=A, new=B
    assert result["prompt_a"] == current
    assert result["prompt_b"] == new


# ---------------------------------------------------------------------------
# Test 28: aggregate_double_run correctly combines two run results
# ---------------------------------------------------------------------------


def test_aggregate_double_run_new_wins_both():
    """When new prompt wins in both runs, aggregate winner must be 'new'."""
    run1 = ABResult(
        winner="new",
        current_score=70.0,
        new_score=80.0,
        margin=10.0,
        dimension_scores={"data_freshness": {"current": 7, "new": 8}},
        reasoning="New is better run 1",
        position_a_was="current",
    )
    run2 = ABResult(
        winner="new",
        current_score=70.0,
        new_score=80.0,
        margin=10.0,
        dimension_scores={"data_freshness": {"current": 7, "new": 8}},
        reasoning="New is better run 2",
        position_a_was="new",
    )

    aggregate = aggregate_double_run(run1, run2)

    assert aggregate.winner == "new"
    # Margin should be averaged
    assert aggregate.margin == pytest.approx(10.0, abs=0.01)


def test_aggregate_double_run_split_gives_current():
    """When results are split (one win each), aggregate winner must be 'current'."""
    run1 = ABResult(
        winner="new",
        current_score=70.0,
        new_score=75.0,
        margin=5.0,
        dimension_scores={"data_freshness": {"current": 7, "new": 8}},
        reasoning="New wins run 1",
        position_a_was="current",
    )
    run2 = ABResult(
        winner="current",
        current_score=70.0,
        new_score=68.0,
        margin=-2.0,
        dimension_scores={"data_freshness": {"current": 7, "new": 6}},
        reasoning="Current wins run 2",
        position_a_was="new",
    )

    aggregate = aggregate_double_run(run1, run2)

    assert aggregate.winner == "current"


def test_aggregate_double_run_preserves_position_a_was():
    """Aggregate result must preserve position_a_was from run 1."""
    run1 = ABResult(
        winner="new",
        current_score=70.0,
        new_score=80.0,
        margin=10.0,
        dimension_scores={"data_freshness": {"current": 7, "new": 8}},
        reasoning="New wins",
        position_a_was="current",
    )
    run2 = ABResult(
        winner="new",
        current_score=70.0,
        new_score=80.0,
        margin=10.0,
        dimension_scores={"data_freshness": {"current": 7, "new": 8}},
        reasoning="New wins",
        position_a_was="new",
    )

    aggregate = aggregate_double_run(run1, run2)

    # Position audit from run1 should be preserved
    assert aggregate.position_a_was == "current"


# ---------------------------------------------------------------------------
# Test 29: check_promotion_criteria applies +2 margin requirement
# ---------------------------------------------------------------------------


def test_check_promotion_criteria_meets_threshold():
    """Promotion criteria: new wins both + margin >= 2.0 -> True."""
    ab_result = ABResult(
        winner="new",
        current_score=70.0,
        new_score=73.0,
        margin=3.0,
        dimension_scores={"data_freshness": {"current": 7, "new": 8}},
        reasoning="Clear improvement",
        position_a_was="current",
    )

    assert check_promotion_criteria(ab_result, min_margin=2.0) is True


def test_check_promotion_criteria_below_margin():
    """Promotion criteria: margin < 2.0 -> False even if winner='new'."""
    ab_result = ABResult(
        winner="new",
        current_score=70.0,
        new_score=71.5,
        margin=1.5,
        dimension_scores={"data_freshness": {"current": 7, "new": 7}},
        reasoning="Marginal improvement",
        position_a_was="current",
    )

    assert check_promotion_criteria(ab_result, min_margin=2.0) is False


def test_check_promotion_criteria_current_wins():
    """Promotion criteria: current wins -> False regardless of margin."""
    ab_result = ABResult(
        winner="current",
        current_score=70.0,
        new_score=68.0,
        margin=-2.0,
        dimension_scores={"data_freshness": {"current": 7, "new": 6}},
        reasoning="Current is better",
        position_a_was="current",
    )

    assert check_promotion_criteria(ab_result, min_margin=2.0) is False
