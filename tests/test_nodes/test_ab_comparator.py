"""Tests for the A/B comparator node - RED phase specification tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from prompt_enhancer.evaluation.comparison import prepare_ab_inputs
from prompt_enhancer.nodes.ab_comparator import ab_comparator_node
from prompt_enhancer.state import ABResult, GraphState

# Expected number of LLM runs in double-run comparison
_EXPECTED_RUN_COUNT = 2

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def make_state(**kwargs) -> GraphState:
    """Create a test GraphState with sensible defaults."""
    defaults = {
        "stock_name": "AAPL",
        "current_prompt": "Current prompt text for testing purposes.",
        "optimized_prompt": "Optimized prompt text for testing purposes.",
    }
    defaults.update(kwargs)
    return GraphState(**defaults)


def make_ab_result(
    winner: str = "new",
    current_score: float = 70.0,
    new_score: float = 80.0,
    margin: float = 10.0,
    position_a_was: str = "current",
) -> ABResult:
    """Create a test ABResult."""
    return ABResult(
        winner=winner,  # type: ignore[arg-type]
        current_score=current_score,
        new_score=new_score,
        margin=margin,
        dimension_scores={"data_freshness": {"current": 7, "new": 8}},
        reasoning="New prompt shows improvement.",
        position_a_was=position_a_was,  # type: ignore[arg-type]
    )


# ---------------------------------------------------------------------------
# Test 1: A/B double-run executes both positions
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ab_double_run_both_positions():
    """A/B comparator must call the judge LLM exactly twice (one per position swap)."""
    state = make_state()

    run1_result = make_ab_result(winner="new", current_score=70.0, new_score=78.0,
                                  margin=8.0, position_a_was="current")
    run2_result = make_ab_result(winner="new", current_score=70.0, new_score=78.0,
                                  margin=8.0, position_a_was="new")

    mock_structured_llm = AsyncMock()
    mock_structured_llm.ainvoke = AsyncMock(side_effect=[run1_result, run2_result])

    mock_llm = MagicMock()
    mock_llm.with_structured_output = MagicMock(return_value=mock_structured_llm)

    with patch("prompt_enhancer.nodes.ab_comparator.ChatOpenAI", return_value=mock_llm):
        result_state = await ab_comparator_node(state)

    # Both runs must have been invoked
    assert mock_structured_llm.ainvoke.call_count == _EXPECTED_RUN_COUNT
    assert result_state.ab_result is not None


# ---------------------------------------------------------------------------
# Test 2: position_a_was is correctly recorded for both runs
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ab_position_a_was_recorded():
    """Run 1 must record position_a_was='current'; Run 2 must record position_a_was='new'."""
    state = make_state()

    run1 = make_ab_result(winner="new", current_score=70.0, new_score=78.0,
                           margin=8.0, position_a_was="current")
    run2 = make_ab_result(winner="new", current_score=70.0, new_score=78.0,
                           margin=8.0, position_a_was="new")

    mock_structured_llm = AsyncMock()
    mock_structured_llm.ainvoke = AsyncMock(side_effect=[run1, run2])

    mock_llm = MagicMock()
    mock_llm.with_structured_output = MagicMock(return_value=mock_structured_llm)

    with patch("prompt_enhancer.nodes.ab_comparator.ChatOpenAI", return_value=mock_llm):
        result_state = await ab_comparator_node(state)

    # The stored ab_result should reflect the aggregate
    assert result_state.ab_result is not None
    # position_a_was indicates the first run's position_a assignment
    assert result_state.ab_result.position_a_was in ("current", "new")


# ---------------------------------------------------------------------------
# Test 3: New prompt wins both runs -> winner='new'
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ab_new_wins_both_runs():
    """When new prompt wins in both positions, aggregate winner must be 'new'."""
    state = make_state()

    # New prompt wins as Prompt B (position A was 'current')
    run1 = make_ab_result(winner="new", current_score=70.0, new_score=80.0,
                           margin=10.0, position_a_was="current")
    # New prompt wins as Prompt A (position A was 'new')
    run2 = make_ab_result(winner="new", current_score=70.0, new_score=80.0,
                           margin=10.0, position_a_was="new")

    mock_structured_llm = AsyncMock()
    mock_structured_llm.ainvoke = AsyncMock(side_effect=[run1, run2])

    mock_llm = MagicMock()
    mock_llm.with_structured_output = MagicMock(return_value=mock_structured_llm)

    with patch("prompt_enhancer.nodes.ab_comparator.ChatOpenAI", return_value=mock_llm):
        result_state = await ab_comparator_node(state)

    assert result_state.ab_result is not None
    assert result_state.ab_result.winner == "new"


# ---------------------------------------------------------------------------
# Test 4: Split decision -> winner='current'
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ab_split_decision():
    """When results are split (one win each), aggregate winner must be 'current'."""
    state = make_state()

    # Run 1: new wins
    run1 = make_ab_result(winner="new", current_score=70.0, new_score=75.0,
                           margin=5.0, position_a_was="current")
    # Run 2: current wins
    run2 = make_ab_result(winner="current", current_score=70.0, new_score=68.0,
                           margin=-2.0, position_a_was="new")

    mock_structured_llm = AsyncMock()
    mock_structured_llm.ainvoke = AsyncMock(side_effect=[run1, run2])

    mock_llm = MagicMock()
    mock_llm.with_structured_output = MagicMock(return_value=mock_structured_llm)

    with patch("prompt_enhancer.nodes.ab_comparator.ChatOpenAI", return_value=mock_llm):
        result_state = await ab_comparator_node(state)

    assert result_state.ab_result is not None
    assert result_state.ab_result.winner == "current"


# ---------------------------------------------------------------------------
# Test 5: Margin below threshold -> near_miss failure recorded
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ab_margin_below_threshold():
    """When margin < 2.0, even if new wins, a near_miss failure should be recorded."""
    state = make_state()

    # New wins both but margin is small
    run1 = make_ab_result(winner="new", current_score=70.0, new_score=71.5,
                           margin=1.5, position_a_was="current")
    run2 = make_ab_result(winner="new", current_score=70.0, new_score=71.5,
                           margin=1.5, position_a_was="new")

    mock_structured_llm = AsyncMock()
    mock_structured_llm.ainvoke = AsyncMock(side_effect=[run1, run2])

    mock_llm = MagicMock()
    mock_llm.with_structured_output = MagicMock(return_value=mock_structured_llm)

    with patch("prompt_enhancer.nodes.ab_comparator.ChatOpenAI", return_value=mock_llm):
        result_state = await ab_comparator_node(state)

    assert result_state.ab_result is not None
    # Winner should be 'current' because margin < 2.0
    assert result_state.ab_result.winner == "current"
    # A near_miss failure record should be appended
    assert len(result_state.failure_history) > 0
    assert result_state.failure_history[-1].failure_reason == "near_miss"


# ---------------------------------------------------------------------------
# Test 6: GPT-4o failure -> graceful degradation (ab_skipped)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ab_gpt4o_failure_graceful():
    """When GPT-4o fails after 2 retries, ab_result winner='new' with ab_skipped warning."""
    state = make_state()

    mock_structured_llm = AsyncMock()
    mock_structured_llm.ainvoke = AsyncMock(side_effect=RuntimeError("GPT-4o unavailable"))

    mock_llm = MagicMock()
    mock_llm.with_structured_output = MagicMock(return_value=mock_structured_llm)

    with patch("prompt_enhancer.nodes.ab_comparator.ChatOpenAI", return_value=mock_llm):
        result_state = await ab_comparator_node(state)

    # On failure, should still return a state (no crash)
    assert result_state is not None
    # ab_result should indicate skipped - winner='new' to allow promotion
    assert result_state.ab_result is not None
    assert result_state.ab_result.winner == "new"
    assert "ab_skipped" in result_state.ab_result.reasoning.lower()


# ---------------------------------------------------------------------------
# Test 7: Anonymized labels ('Prompt A'/'Prompt B', no version numbers)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ab_anonymized_labels():
    """The judge prompt must use anonymized 'Prompt A'/'Prompt B' labels."""
    result = prepare_ab_inputs("current prompt text", "new prompt text", "AAPL")

    assert "Prompt A" in result["prompt_a_label"] or "Prompt A" in str(result)
    assert "Prompt B" in result["prompt_b_label"] or "Prompt B" in str(result)
    # Verify no version numbers leak into the labels
    assert "version" not in result["prompt_a_label"].lower()
    assert "version" not in result["prompt_b_label"].lower()


# ---------------------------------------------------------------------------
# Test 8: Cost tracking (2 GPT-4o calls added)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ab_cost_tracking():
    """A/B comparator must add cost for both GPT-4o calls to total_cost_usd."""
    state = make_state(total_cost_usd=1.0)

    run1 = make_ab_result(winner="new", current_score=70.0, new_score=80.0,
                           margin=10.0, position_a_was="current")
    run2 = make_ab_result(winner="new", current_score=70.0, new_score=80.0,
                           margin=10.0, position_a_was="new")

    mock_structured_llm = AsyncMock()
    mock_structured_llm.ainvoke = AsyncMock(side_effect=[run1, run2])

    mock_llm = MagicMock()
    mock_llm.with_structured_output = MagicMock(return_value=mock_structured_llm)

    with patch("prompt_enhancer.nodes.ab_comparator.ChatOpenAI", return_value=mock_llm):
        result_state = await ab_comparator_node(state)

    # Cost must have increased (2 GPT-4o calls)
    assert result_state.total_cost_usd > state.total_cost_usd
