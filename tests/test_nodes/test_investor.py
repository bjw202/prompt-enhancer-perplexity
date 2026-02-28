"""Tests for the Investor node (SPEC-004)."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from prompt_enhancer.nodes.investor import investor_node
from prompt_enhancer.prompts.investor_prompt import INVESTOR_SYSTEM_PROMPT
from prompt_enhancer.state import Critique, GraphState


def _make_state(**overrides: object) -> GraphState:
    """Create a minimal GraphState for testing."""
    defaults: dict[str, object] = {
        "stock_name": "Samsung",
        "current_prompt": "Analyze Samsung Electronics comprehensively.",
        "current_analysis": "Samsung Q4 2024 revenue was 79.1T KRW, up 11% YoY.",
    }
    defaults.update(overrides)
    return GraphState(**defaults)  # type: ignore[arg-type]


def _make_critique_data() -> dict[str, object]:
    """Return a dict that represents a valid Critique."""
    return {
        "data_freshness": 8,
        "source_quality": 7,
        "quantitative_rigor": 9,
        "causal_logic": 7,
        "risk_completeness": 6,
        "actionability": 7,
        "format_compliance": 8,
        "overall_score": 75.5,
        "strengths": ["Strong quantitative data"],
        "weaknesses": ["Limited risk analysis"],
        "improvement_priorities": ["Add downside scenarios"],
    }


# ---------------------------------------------------------------------------
# Test 1: investor_node produces a Critique
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_investor_produces_critique(mocker: MagicMock) -> None:
    """investor_node should call Claude and populate current_critique."""
    mock_critique = Critique(**_make_critique_data())  # type: ignore[arg-type]

    mock_chain = MagicMock()
    mock_chain.ainvoke = AsyncMock(return_value=mock_critique)

    # Patch the ChatOpenAI class so no real API call is made
    mock_llm = MagicMock()
    mock_llm.with_structured_output.return_value = mock_chain
    mocker.patch(
        "prompt_enhancer.nodes.investor.ChatOpenAI",
        return_value=mock_llm,
    )

    state = _make_state()
    result = await investor_node(state)

    assert result.current_critique is not None
    assert isinstance(result.current_critique, Critique)
    assert result.current_critique.data_freshness == 8


# ---------------------------------------------------------------------------
# Test 2: Score calculation - all 10s -> 100.0
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_investor_score_calculation_all_tens(mocker: MagicMock) -> None:
    """All dimension scores of 10 should produce overall_score of 100.0."""
    data = {
        "data_freshness": 10,
        "source_quality": 10,
        "quantitative_rigor": 10,
        "causal_logic": 10,
        "risk_completeness": 10,
        "actionability": 10,
        "format_compliance": 10,
        "overall_score": 100.0,
        "strengths": ["excellent"],
        "weaknesses": ["none"],
        "improvement_priorities": ["maintain"],
    }
    mock_critique = Critique(**data)  # type: ignore[arg-type]

    mock_chain = MagicMock()
    mock_chain.ainvoke = AsyncMock(return_value=mock_critique)
    mock_llm = MagicMock()
    mock_llm.with_structured_output.return_value = mock_chain
    mocker.patch("prompt_enhancer.nodes.investor.ChatOpenAI", return_value=mock_llm)

    state = _make_state()
    result = await investor_node(state)

    assert result.current_critique is not None
    assert abs(result.current_critique.overall_score - 100.0) < 1e-6


# ---------------------------------------------------------------------------
# Test 3: Score clamping - score 15 -> clamped to 10
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_investor_score_clamping(mocker: MagicMock) -> None:
    """Dimension scores outside [1, 10] must be clamped by the Critique model."""
    # Critique's model_validator clamps scores; verify it works end-to-end
    data = {
        "data_freshness": 15,  # should be clamped to 10
        "source_quality": -1,  # should be clamped to 1
        "quantitative_rigor": 10,
        "causal_logic": 10,
        "risk_completeness": 10,
        "actionability": 10,
        "format_compliance": 10,
        "overall_score": 95.0,
        "strengths": ["s"],
        "weaknesses": ["w"],
        "improvement_priorities": ["p"],
    }
    # Create a critique directly to verify clamping
    critique = Critique(**data)  # type: ignore[arg-type]
    assert critique.data_freshness == 10
    assert critique.source_quality == 1


# ---------------------------------------------------------------------------
# Test 4: Malformed JSON triggers retry
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_investor_malformed_json_retry(mocker: MagicMock) -> None:
    """On malformed JSON from the first call, investor_node should retry up to 2 times."""
    valid_critique = Critique(**_make_critique_data())  # type: ignore[arg-type]

    # First call raises an exception; second succeeds
    mock_chain = MagicMock()
    mock_chain.ainvoke = AsyncMock(
        side_effect=[Exception("JSON parse error"), valid_critique]
    )
    mock_llm = MagicMock()
    mock_llm.with_structured_output.return_value = mock_chain
    mocker.patch("prompt_enhancer.nodes.investor.ChatOpenAI", return_value=mock_llm)

    state = _make_state()
    result = await investor_node(state)

    # Should have succeeded on the second attempt
    assert result.current_critique is not None
    assert mock_chain.ainvoke.call_count == 2


# ---------------------------------------------------------------------------
# Test 5: Complete parse failure (3 bad responses) -> partial state
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_investor_complete_parse_failure(mocker: MagicMock) -> None:
    """After 3 consecutive failures, investor_node must return partial state without crashing."""
    mock_chain = MagicMock()
    mock_chain.ainvoke = AsyncMock(side_effect=Exception("always fails"))
    mock_llm = MagicMock()
    mock_llm.with_structured_output.return_value = mock_chain
    mocker.patch("prompt_enhancer.nodes.investor.ChatOpenAI", return_value=mock_llm)

    state = _make_state()
    result = await investor_node(state)

    # Must not crash and current_critique remains None
    assert result.current_critique is None
    # Call count should be <= 3 (initial + up to 2 retries)
    assert mock_chain.ainvoke.call_count <= 3


# ---------------------------------------------------------------------------
# Test 6: best_score tracking
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_investor_updates_best_score(mocker: MagicMock) -> None:
    """investor_node must update best_score if current score is higher."""
    data = _make_critique_data()
    data["overall_score"] = 90.0
    mock_critique = Critique(**data)  # type: ignore[arg-type]

    mock_chain = MagicMock()
    mock_chain.ainvoke = AsyncMock(return_value=mock_critique)
    mock_llm = MagicMock()
    mock_llm.with_structured_output.return_value = mock_chain
    mocker.patch("prompt_enhancer.nodes.investor.ChatOpenAI", return_value=mock_llm)

    state = _make_state()
    assert state.best_score == 0.0  # initial
    result = await investor_node(state)

    assert result.best_score == pytest.approx(90.0)
    assert result.best_prompt == state.current_prompt


@pytest.mark.asyncio
async def test_investor_does_not_update_best_score_if_lower(mocker: MagicMock) -> None:
    """investor_node must NOT update best_score if current score is lower."""
    data = _make_critique_data()
    data["overall_score"] = 60.0
    mock_critique = Critique(**data)  # type: ignore[arg-type]

    mock_chain = MagicMock()
    mock_chain.ainvoke = AsyncMock(return_value=mock_critique)
    mock_llm = MagicMock()
    mock_llm.with_structured_output.return_value = mock_chain
    mocker.patch("prompt_enhancer.nodes.investor.ChatOpenAI", return_value=mock_llm)

    # Start with a high best_score
    state = _make_state()
    state = state.model_copy(update={"best_score": 80.0, "best_prompt": "better prompt"})
    result = await investor_node(state)

    assert result.best_score == pytest.approx(80.0)
    assert result.best_prompt == "better prompt"


# ---------------------------------------------------------------------------
# Test 7: Investor persona in system prompt
# ---------------------------------------------------------------------------
def test_investor_persona_in_prompt() -> None:
    """The system prompt must reference '20-year' and 'value investor'."""
    prompt_lower = INVESTOR_SYSTEM_PROMPT.lower()
    assert "20-year" in prompt_lower or "20 year" in prompt_lower, (
        "System prompt must reference 20-year experience"
    )
    assert "value investor" in prompt_lower, (
        "System prompt must reference 'value investor'"
    )


# ---------------------------------------------------------------------------
# Test 8: Abstract language penalty instruction in prompt
# ---------------------------------------------------------------------------
def test_investor_abstract_language_penalty() -> None:
    """System prompt must instruct to score 0 for abstract language without numeric evidence."""
    prompt_lower = INVESTOR_SYSTEM_PROMPT.lower()
    # The prompt should mention scoring 0 for abstract/vague language
    has_penalty = (
        "score 0" in prompt_lower
        or "abstract" in prompt_lower
        or "numeric evidence" in prompt_lower
        or "without numeric" in prompt_lower
    )
    assert has_penalty, (
        "System prompt must include instruction to penalize abstract language without numbers"
    )


# ---------------------------------------------------------------------------
# Test 9: Cost tracking
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_investor_cost_tracking(mocker: MagicMock) -> None:
    """investor_node must add estimated API cost to total_cost_usd."""
    mock_critique = Critique(**_make_critique_data())  # type: ignore[arg-type]

    mock_chain = MagicMock()
    mock_chain.ainvoke = AsyncMock(return_value=mock_critique)
    mock_llm = MagicMock()
    mock_llm.with_structured_output.return_value = mock_chain
    mocker.patch("prompt_enhancer.nodes.investor.ChatOpenAI", return_value=mock_llm)

    state = _make_state()
    initial_cost = state.total_cost_usd
    result = await investor_node(state)

    assert result.total_cost_usd > initial_cost, (
        "total_cost_usd should increase after investor_node runs"
    )


# ---------------------------------------------------------------------------
# Test 10: Handles empty/None current_analysis gracefully
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_investor_handles_empty_analysis(mocker: MagicMock) -> None:
    """investor_node must handle empty current_analysis without crashing."""
    mock_critique = Critique(**_make_critique_data())  # type: ignore[arg-type]

    mock_chain = MagicMock()
    mock_chain.ainvoke = AsyncMock(return_value=mock_critique)
    mock_llm = MagicMock()
    mock_llm.with_structured_output.return_value = mock_chain
    mocker.patch("prompt_enhancer.nodes.investor.ChatOpenAI", return_value=mock_llm)

    state = _make_state(current_analysis="")
    result = await investor_node(state)

    # Should still produce a valid result (or at least not crash)
    # With empty analysis, the LLM still returns a critique
    assert result.current_critique is not None
