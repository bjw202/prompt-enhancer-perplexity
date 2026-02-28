"""Tests for the 7-dimension evaluation rubric."""

from prompt_enhancer.evaluation.rubric import RUBRIC_DIMENSIONS, RubricDimension
from prompt_enhancer.state import DIMENSION_WEIGHTS


def test_rubric_weights_sum_to_one() -> None:
    """All rubric dimension weights must sum to 1.0."""
    total = sum(dim.weight for dim in RUBRIC_DIMENSIONS)
    assert abs(total - 1.0) < 1e-9, f"Weights sum to {total}, expected 1.0"


def test_rubric_all_dimensions_defined() -> None:
    """All 7 required dimensions must be present in the rubric."""
    expected_names = set(DIMENSION_WEIGHTS.keys())
    actual_names = {dim.name for dim in RUBRIC_DIMENSIONS}
    assert actual_names == expected_names, f"Missing dimensions: {expected_names - actual_names}"


def test_rubric_dimension_dataclass_fields() -> None:
    """Each RubricDimension must have all required fields."""
    for dim in RUBRIC_DIMENSIONS:
        assert isinstance(dim, RubricDimension)
        assert dim.name
        assert isinstance(dim.weight, float)
        assert dim.description
        assert dim.score_1
        assert dim.score_5
        assert dim.score_10


def test_rubric_weights_match_dimension_weights() -> None:
    """Rubric weights must match DIMENSION_WEIGHTS from state.py."""
    for dim in RUBRIC_DIMENSIONS:
        expected_weight = DIMENSION_WEIGHTS[dim.name]
        assert abs(dim.weight - expected_weight) < 1e-9, (
            f"Dimension '{dim.name}' weight {dim.weight} != {expected_weight}"
        )


def test_rubric_dimension_names() -> None:
    """Check all 7 dimension names are correct."""
    names = {dim.name for dim in RUBRIC_DIMENSIONS}
    assert "data_freshness" in names
    assert "source_quality" in names
    assert "quantitative_rigor" in names
    assert "causal_logic" in names
    assert "risk_completeness" in names
    assert "actionability" in names
    assert "format_compliance" in names
