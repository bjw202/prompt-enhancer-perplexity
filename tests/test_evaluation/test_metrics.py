"""Tests for score calculation and comparison metrics."""

import pytest

from prompt_enhancer.evaluation.metrics import (
    calculate_weighted_score,
    compare_critiques,
    format_score_breakdown,
)
from prompt_enhancer.state import Critique


def _make_critique(score: int) -> Critique:
    """Helper to create a Critique with uniform scores across all dimensions."""
    return Critique(
        data_freshness=score,
        source_quality=score,
        quantitative_rigor=score,
        causal_logic=score,
        risk_completeness=score,
        actionability=score,
        format_compliance=score,
        overall_score=score * 10.0,
        strengths=["strength"],
        weaknesses=["weakness"],
        improvement_priorities=["priority"],
    )


_ALL_DIMS = [
    "data_freshness", "source_quality", "quantitative_rigor",
    "causal_logic", "risk_completeness", "actionability",
    "format_compliance",
]


def test_calculate_weighted_score_all_tens() -> None:
    """All dimensions at 10 should yield 100.0."""
    scores = dict.fromkeys(_ALL_DIMS, 10)
    result = calculate_weighted_score(scores)
    assert abs(result - 100.0) < 1e-6


def test_calculate_weighted_score_all_fives() -> None:
    """All dimensions at 5 should yield 50.0."""
    scores = dict.fromkeys(_ALL_DIMS, 5)
    result = calculate_weighted_score(scores)
    assert abs(result - 50.0) < 1e-6


def test_calculate_weighted_score_all_ones() -> None:
    """All dimensions at 1 should yield 10.0."""
    scores = dict.fromkeys(_ALL_DIMS, 1)
    result = calculate_weighted_score(scores)
    assert abs(result - 10.0) < 1e-6


def test_calculate_weighted_score_known_inputs() -> None:
    """Test with known mixed inputs to verify weighted calculation."""
    # data_freshness=10 (weight 0.20), rest=1
    # = (10*0.20 + 1*0.15 + 1*0.20 + 1*0.15 + 1*0.10 + 1*0.10 + 1*0.10) * 10
    # = (2.0 + 0.15 + 0.20 + 0.15 + 0.10 + 0.10 + 0.10) * 10
    # = 2.80 * 10 = 28.0
    scores = {
        "data_freshness": 10,
        "source_quality": 1,
        "quantitative_rigor": 1,
        "causal_logic": 1,
        "risk_completeness": 1,
        "actionability": 1,
        "format_compliance": 1,
    }
    result = calculate_weighted_score(scores)
    assert abs(result - 28.0) < 1e-6


def test_format_score_breakdown_contains_dimensions() -> None:
    """format_score_breakdown output must contain all dimension names."""
    critique = _make_critique(7)
    output = format_score_breakdown(critique)
    assert "data_freshness" in output
    assert "source_quality" in output
    assert "quantitative_rigor" in output
    assert "causal_logic" in output
    assert "risk_completeness" in output
    assert "actionability" in output
    assert "format_compliance" in output


def test_format_score_breakdown_contains_overall() -> None:
    """format_score_breakdown must include the overall score."""
    critique = _make_critique(8)
    output = format_score_breakdown(critique)
    assert "overall" in output.lower() or "70" in output or "80" in output


def test_format_score_breakdown_is_string() -> None:
    """format_score_breakdown must return a string."""
    critique = _make_critique(5)
    result = format_score_breakdown(critique)
    assert isinstance(result, str)
    assert len(result) > 0


def test_compare_critiques_returns_dict() -> None:
    """compare_critiques must return a dict with per-dimension deltas."""
    old = _make_critique(3)
    new = _make_critique(7)
    result = compare_critiques(old, new)
    assert isinstance(result, dict)


def test_compare_critiques_per_dimension_deltas() -> None:
    """compare_critiques must include delta for each dimension."""
    old = _make_critique(3)
    new = _make_critique(7)
    result = compare_critiques(old, new)
    # Each dimension should have a delta of +4
    for dim in ["data_freshness", "source_quality", "quantitative_rigor",
                "causal_logic", "risk_completeness", "actionability", "format_compliance"]:
        assert dim in result
        assert result[dim] == pytest.approx(4)


def test_compare_critiques_overall_delta() -> None:
    """compare_critiques must include overall_score delta."""
    old = _make_critique(3)
    new = _make_critique(7)
    result = compare_critiques(old, new)
    assert "overall_score" in result
