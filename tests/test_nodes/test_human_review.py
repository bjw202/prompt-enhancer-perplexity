"""Tests for the human review node - RED phase specification tests."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from prompt_enhancer.nodes.human_review import human_review_node
from prompt_enhancer.state import GraphState

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def make_state(**kwargs) -> GraphState:
    """Create a test GraphState with sensible defaults."""
    defaults = {
        "stock_name": "AAPL",
        "current_prompt": "Current prompt text for testing.",
        "optimized_prompt": "Optimized prompt text for testing.",
    }
    defaults.update(kwargs)
    return GraphState(**defaults)


# ---------------------------------------------------------------------------
# Test 24: Human review uses interrupt() to pause execution
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_human_review_interrupt():
    """Human review node must call langgraph interrupt() to pause graph execution."""
    state = make_state()

    # interrupt() raises GraphInterrupt which pauses LangGraph
    mock_interrupt = MagicMock(side_effect=Exception("GraphInterrupt"))

    with patch("prompt_enhancer.nodes.human_review.interrupt", mock_interrupt), \
            pytest.raises(Exception, match="GraphInterrupt"):
        await human_review_node(state)

    # Verify interrupt was called (not just crashed)
    mock_interrupt.assert_called_once()


# ---------------------------------------------------------------------------
# Test 25: --auto-approve flag skips human checkpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_human_review_auto_approve():
    """When auto_approve=True, human review must skip interrupt and approve directly."""
    state = make_state()

    mock_interrupt = MagicMock()

    with patch("prompt_enhancer.nodes.human_review.interrupt", mock_interrupt), \
            patch("prompt_enhancer.nodes.human_review.AUTO_APPROVE", True):
        result_state = await human_review_node(state)

    # interrupt should NOT be called in auto-approve mode
    mock_interrupt.assert_not_called()
    # Result state should reflect approval (optimized_prompt promoted)
    assert result_state is not None


# ---------------------------------------------------------------------------
# Test 26: 30-minute timeout -> auto-reject
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_human_review_timeout():
    """Human review must record a rejection failure when review times out."""
    state = make_state()

    # Simulate a timeout scenario where the human doesn't respond
    # We test the timeout handling by mocking the interrupt to return after timeout
    mock_interrupt = MagicMock(return_value={"decision": "timeout"})

    with patch("prompt_enhancer.nodes.human_review.interrupt", mock_interrupt):
        result_state = await human_review_node(state)

    # On timeout, should add a human_reject failure record
    assert result_state is not None
    failure_reasons = [f.failure_reason for f in result_state.failure_history]
    assert "human_reject" in failure_reasons
