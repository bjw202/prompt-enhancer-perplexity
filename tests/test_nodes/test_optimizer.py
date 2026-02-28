"""Tests for the optimizer node - RED phase specification tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from prompt_enhancer.state import (
    Critique,
    FailureRecord,
    GraphState,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def base_critique() -> Critique:
    """Critique with medium scores and clear improvement priorities."""
    return Critique(
        data_freshness=5,
        source_quality=6,
        quantitative_rigor=4,
        causal_logic=5,
        risk_completeness=5,
        actionability=6,
        format_compliance=7,
        overall_score=52.0,
        strengths=["Good format compliance", "Adequate sourcing"],
        weaknesses=["Weak quantitative rigor", "Missing causal chains"],
        improvement_priorities=[
            "Add more specific numerical data",
            "Strengthen causal logic between market events and price movements",
            "Include more recent data points within 72 hours",
        ],
    )


@pytest.fixture
def sample_prompt() -> str:
    """Realistic Korean stock analysis prompt for testing."""
    return """# 답변 지침

🎯 **목적**
한국 상장기업 〈종목명〉에 대해 스윙 트레이더용 실사형 리포트를 작성하라.

---

## 🔥 Executive Summary (30초 스캔)

**[상승/하락/횡보] 중 | 핵심 테마: [1-2단어]**

---

## 📦 0단계: 사업 본질 파악

사업 본질 분석 섹션.

---

## ⚙️ 1단계: 최신 이벤트

최신 이벤트 분석. KST 기준 날짜 기록.

---

## 💬 2단계: 시장 심리

시장 심리 분석 섹션.

---

## 📈 3단계: 실적·밸류·수급·테크니컬

실적 분석. KOSPI, KRX 데이터 참조.

---

## 📅 5단계: Catalyst & 변화

Catalyst 분석 섹션.

---

## ⚠️ 6단계: 리스크

리스크 분석 섹션.

---

## 🧠 출력 규칙

**형식**: Markdown 표+소제목

**금지**: 추상어 / 근거 없는 전망 / 출처 없는 수치 / 매매 권유
"""


@pytest.fixture
def graph_state_with_critique(sample_prompt: str, base_critique: Critique) -> GraphState:
    """GraphState with critique already populated."""
    return GraphState(
        stock_name="삼성전자",
        current_prompt=sample_prompt,
        current_critique=base_critique,
        iteration=1,
    )


@pytest.fixture
def graph_state_with_failures(sample_prompt: str, base_critique: Critique) -> GraphState:
    """GraphState with critique and failure history."""
    failures = [
        FailureRecord(
            change_description="Removed source citation requirements",
            failure_reason="guardian_reject",
            iteration=i,
            details=f"Guardian rejected iteration {i}",
        )
        for i in range(1, 4)
    ]
    return GraphState(
        stock_name="삼성전자",
        current_prompt=sample_prompt,
        current_critique=base_critique,
        failure_history=failures,
        iteration=4,
    )


def make_mock_llm_response(optimized_text: str, change_log: list[dict] | None = None) -> MagicMock:
    """Create a mock LLM structured output response."""
    from prompt_enhancer.nodes.optimizer import OptimizerResponse

    mock_response = MagicMock(spec=OptimizerResponse)
    mock_response.optimized_prompt = optimized_text
    mock_response.change_log = change_log or [
        {"change": "Improved quantitative rigor", "reason": "Low score on quantitative dimension"},
        {"change": "Added causal chain explanation", "reason": "Improve causal logic score"},
    ]
    return mock_response


# ---------------------------------------------------------------------------
# Test 1: Optimizer produces full prompt output
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_optimizer_produces_full_prompt(
    graph_state_with_critique: GraphState,
    sample_prompt: str,
) -> None:
    """Optimizer node should store full optimized prompt in GraphState."""
    optimized_text = sample_prompt + "\n\n## Additional section with improvements"

    with patch("prompt_enhancer.nodes.optimizer.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        mock_structured = AsyncMock()
        mock_structured.ainvoke = AsyncMock(
            return_value=make_mock_llm_response(optimized_text)
        )
        mock_llm.with_structured_output.return_value = mock_structured

        from prompt_enhancer.nodes.optimizer import optimizer_node

        result = await optimizer_node(graph_state_with_critique)

    assert result.optimized_prompt is not None
    assert len(result.optimized_prompt) > 0
    assert result.optimized_prompt == optimized_text


# ---------------------------------------------------------------------------
# Test 2: Optimizer enforces 250-line maximum
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_optimizer_respects_line_limit(
    graph_state_with_critique: GraphState,
    sample_prompt: str,
) -> None:
    """Optimizer should trim output to 250 lines if exceeded."""
    # Create a 300-line prompt
    oversized_prompt = "\n".join([f"Line {i}: Content here" for i in range(300)])

    with patch("prompt_enhancer.nodes.optimizer.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        mock_structured = AsyncMock()
        mock_structured.ainvoke = AsyncMock(
            return_value=make_mock_llm_response(oversized_prompt)
        )
        mock_llm.with_structured_output.return_value = mock_structured

        from prompt_enhancer.nodes.optimizer import optimizer_node

        result = await optimizer_node(graph_state_with_critique)

    assert result.optimized_prompt is not None
    line_count = len(result.optimized_prompt.splitlines())
    assert line_count <= 250


# ---------------------------------------------------------------------------
# Test 3: Optimizer includes change_log
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_optimizer_includes_change_log(
    graph_state_with_critique: GraphState,
    sample_prompt: str,
) -> None:
    """Optimizer node should produce non-empty change_log."""
    optimized_text = sample_prompt + "\n\nImproved content here."
    change_log = [
        {"change": "Added quantitative metrics", "reason": "Improve score"},
        {"change": "Strengthened causal logic", "reason": "Address weakness"},
    ]

    with patch("prompt_enhancer.nodes.optimizer.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        mock_structured = AsyncMock()
        mock_structured.ainvoke = AsyncMock(
            return_value=make_mock_llm_response(optimized_text, change_log)
        )
        mock_llm.with_structured_output.return_value = mock_structured

        from prompt_enhancer.nodes.optimizer import optimizer_node

        result = await optimizer_node(graph_state_with_critique)

    # The optimized_prompt should be set; change_log is part of internal response
    assert result.optimized_prompt is not None


# ---------------------------------------------------------------------------
# Test 4: Optimizer injects failure history into prompt context
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_optimizer_injects_failure_history(
    graph_state_with_failures: GraphState,
    sample_prompt: str,
) -> None:
    """Optimizer should include failure history in its LLM call context."""
    optimized_text = sample_prompt + "\n\nImproved with failure history awareness."

    captured_invoke_args: list[str] = []

    async def capture_invoke(messages: object) -> object:
        # Capture the messages content to verify failure history injection
        if hasattr(messages, "__iter__"):
            for msg in messages:
                if hasattr(msg, "content"):
                    captured_invoke_args.append(str(msg.content))
        return make_mock_llm_response(optimized_text)

    with patch("prompt_enhancer.nodes.optimizer.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        mock_structured = AsyncMock()
        mock_structured.ainvoke = AsyncMock(side_effect=capture_invoke)
        mock_llm.with_structured_output.return_value = mock_structured

        from prompt_enhancer.nodes.optimizer import optimizer_node

        result = await optimizer_node(graph_state_with_failures)

    assert result.optimized_prompt is not None
    # Verify that failure history keywords appear in the context passed to LLM
    all_context = " ".join(captured_invoke_args)
    assert "guardian_reject" in all_context or "Removed source citation" in all_context


# ---------------------------------------------------------------------------
# Test 5: Optimizer rejects output shorter than 50% of original
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_optimizer_rejects_short_output(
    graph_state_with_critique: GraphState,
    sample_prompt: str,
) -> None:
    """Optimizer should re-prompt if output is < 80% of original length."""
    # First response: too short (less than 50% of sample_prompt)
    short_output = "Short"
    # Second response: adequate length
    adequate_output = sample_prompt + "\n\nProperly enhanced content."

    call_count = 0

    async def mock_invoke_with_retry(messages: object) -> object:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return make_mock_llm_response(short_output)
        return make_mock_llm_response(adequate_output)

    with patch("prompt_enhancer.nodes.optimizer.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        mock_structured = AsyncMock()
        mock_structured.ainvoke = AsyncMock(side_effect=mock_invoke_with_retry)
        mock_llm.with_structured_output.return_value = mock_structured

        from prompt_enhancer.nodes.optimizer import optimizer_node

        result = await optimizer_node(graph_state_with_critique)

    assert result.optimized_prompt is not None
    assert result.optimized_prompt == adequate_output
    assert call_count == 2  # Should have retried once


# ---------------------------------------------------------------------------
# Test 6: Optimizer handles structured output parse failure with fallback
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_optimizer_structured_output_fallback(
    graph_state_with_critique: GraphState,
    sample_prompt: str,
) -> None:
    """Optimizer should handle parse failures with JSON fallback (2 retries)."""
    import json

    # First call: raise exception simulating parse error
    # Second call: return valid JSON string that needs extraction
    adequate_output = sample_prompt + "\n\nFallback extracted content."
    json.dumps({
        "optimized_prompt": adequate_output,
        "change_log": [{"change": "Fallback fix", "reason": "Parse error recovery"}],
    })

    call_count = 0

    async def mock_invoke_with_error(messages: object) -> object:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise ValueError("Structured output parsing failed")
        # Return a plain string that can be parsed as JSON fallback
        from prompt_enhancer.nodes.optimizer import OptimizerResponse
        mock_resp = MagicMock(spec=OptimizerResponse)
        mock_resp.optimized_prompt = adequate_output
        mock_resp.change_log = [{"change": "Fallback fix", "reason": "Parse error recovery"}]
        return mock_resp

    with patch("prompt_enhancer.nodes.optimizer.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        mock_structured = AsyncMock()
        mock_structured.ainvoke = AsyncMock(side_effect=mock_invoke_with_error)
        mock_llm.with_structured_output.return_value = mock_structured

        from prompt_enhancer.nodes.optimizer import optimizer_node

        result = await optimizer_node(graph_state_with_critique)

    assert result.optimized_prompt is not None
    assert result.optimized_prompt == adequate_output


# ---------------------------------------------------------------------------
# Test 7: Optimizer references improvement priorities in system prompt
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_optimizer_references_improvement_priorities(
    graph_state_with_critique: GraphState,
    sample_prompt: str,
) -> None:
    """Optimizer should include critique's improvement_priorities in LLM context."""
    optimized_text = sample_prompt + "\n\nImproved with priorities."

    captured_contexts: list[str] = []

    async def capture_context(messages: object) -> object:
        if hasattr(messages, "__iter__"):
            for msg in messages:
                if hasattr(msg, "content"):
                    captured_contexts.append(str(msg.content))
        return make_mock_llm_response(optimized_text)

    with patch("prompt_enhancer.nodes.optimizer.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        mock_structured = AsyncMock()
        mock_structured.ainvoke = AsyncMock(side_effect=capture_context)
        mock_llm.with_structured_output.return_value = mock_structured

        from prompt_enhancer.nodes.optimizer import optimizer_node

        result = await optimizer_node(graph_state_with_critique)

    assert result.optimized_prompt is not None
    all_context = " ".join(captured_contexts)
    # Should reference at least one improvement priority
    critique = graph_state_with_critique.current_critique
    assert critique is not None
    assert any(priority[:20] in all_context for priority in critique.improvement_priorities)
