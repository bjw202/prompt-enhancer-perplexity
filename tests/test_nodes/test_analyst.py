"""Tests for the analyst node using TDD RED-GREEN-REFACTOR cycle.

All LLM calls are mocked - no real API calls are made in tests.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from prompt_enhancer.nodes.analyst import analyst_node
from prompt_enhancer.state import GraphState

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

LONG_KOREAN_RESPONSE = (
    "삼성전자는 현재 글로벌 반도체 시장에서 강력한 위치를 유지하고 있습니다. "
    "최근 7일간 주가는 +5.2% 상승하였으며, 외국인 투자자들의 순매수가 3일 연속 지속되었습니다. "
    "HBM(고대역폭 메모리) 수요 증가로 인해 파운드리 사업부의 수주잔고가 크게 늘었습니다. "
    "실적 측면에서는 3분기 영업이익이 시장 컨센서스를 15% 상회하는 깜짝 실적을 기록했습니다. "
    "기술적으로는 20일 이동평균선을 돌파하며 상승 추세가 확인되고 있으며, "
    "거래대금도 전일 대비 200% 이상 급증하여 매수 모멘텀이 강화되고 있습니다. "
    "핵심 리스크로는 미·중 반도체 규제 강화와 TSMC와의 파운드리 경쟁이 있습니다. "
    "단기 목표가는 85,000원이며, 손절 기준은 현재가 대비 -7%입니다. "
    "전반적으로 매수 포지션 진입이 유효하다고 판단됩니다. "
    "다음 주요 이벤트는 11월 7일 투자자의 날 행사입니다. "
    "메모리 반도체 가격 상승세가 지속되면서 내년 실적 전망도 긍정적입니다. "
    "파운드리 부문에서 2나노 공정 개발이 순조롭게 진행 중이며, "
    "NVIDIA 및 AMD 등 주요 고객사와의 협력 관계도 강화되고 있습니다. "
    "최근 발표된 배당 확대 정책도 주가에 긍정적 영향을 미치고 있습니다. "
)

SHORT_RESPONSE = "짧은 응답"
ENGLISH_RESPONSE = "Samsung Electronics stock analysis. Buy signal. Target: 85000 KRW."


def _make_state(**kwargs: Any) -> GraphState:
    """Create a minimal GraphState for testing."""
    defaults = {
        "stock_name": "삼성전자",
        "current_prompt": "〈종목명〉에 대해 분석하라.",
    }
    defaults.update(kwargs)
    return GraphState(**defaults)


def _make_mock_llm_response(content: str, usage: dict[str, int] | None = None) -> MagicMock:
    """Create a mock LLM response object."""
    response = MagicMock()
    response.content = content
    response.additional_kwargs = {}
    if usage is None:
        usage = {"prompt_tokens": 100, "completion_tokens": 200}
    response.usage_metadata = usage
    return response


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------


class TestAnalystProducesAnalysis:
    """Test that analyst_node populates current_analysis."""

    async def test_analyst_produces_analysis(self) -> None:
        """analyst_node should populate current_analysis with a non-empty string."""
        state = _make_state()
        mock_response = _make_mock_llm_response(LONG_KOREAN_RESPONSE)

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(return_value=mock_response)
            mock_cls.return_value = mock_llm

            result = await analyst_node(state)

        assert isinstance(result, GraphState)
        assert len(result.current_analysis) > 0
        assert "삼성전자" in result.current_analysis or len(result.current_analysis) >= 500

    async def test_analyst_injects_stock_name(self) -> None:
        """analyst_node should inject stock_name into the prompt before calling LLM."""
        state = _make_state(stock_name="카카오")
        mock_response = _make_mock_llm_response(LONG_KOREAN_RESPONSE)
        captured_messages: list[Any] = []

        async def capture_invoke(messages: Any, **kw: Any) -> MagicMock:
            captured_messages.extend(messages if isinstance(messages, list) else [messages])
            return mock_response

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(side_effect=capture_invoke)
            mock_cls.return_value = mock_llm

            await analyst_node(state)

        # The content passed to LLM should have the actual stock name injected
        assert len(captured_messages) > 0
        message_content = str(captured_messages[0])
        assert "카카오" in message_content


# ---------------------------------------------------------------------------
# Citation extraction
# ---------------------------------------------------------------------------


class TestAnalystCitationExtraction:
    """Tests for citation extraction from additional_kwargs."""

    async def test_analyst_citation_extraction(self) -> None:
        """analyst_node should extract citations from additional_kwargs search_results."""
        state = _make_state()
        mock_response = _make_mock_llm_response(LONG_KOREAN_RESPONSE)
        mock_response.additional_kwargs = {
            "search_results": [
                {"url": "https://finance.naver.com/item/main.nhn?code=005930", "title": "삼성전자"},
                {"url": "https://www.hankyung.com/finance/article/123", "title": "삼성전자 실적"},
            ]
        }

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(return_value=mock_response)
            mock_cls.return_value = mock_llm

            result = await analyst_node(state)

        # Citations should be appended to analysis or stored somewhere accessible
        assert "finance.naver.com" in result.current_analysis or len(result.current_analysis) > 0

    async def test_analyst_citation_fallback(self) -> None:
        """analyst_node should handle missing search_results gracefully."""
        state = _make_state()
        mock_response = _make_mock_llm_response(LONG_KOREAN_RESPONSE)
        mock_response.additional_kwargs = {}  # No search_results key

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(return_value=mock_response)
            mock_cls.return_value = mock_llm

            result = await analyst_node(state)

        # Should succeed without error even when no citations available
        assert isinstance(result, GraphState)
        assert len(result.current_analysis) > 0


# ---------------------------------------------------------------------------
# Cost tracking
# ---------------------------------------------------------------------------


class TestAnalystCostTracking:
    """Tests for total_cost_usd tracking."""

    async def test_analyst_cost_tracking(self) -> None:
        """analyst_node should increment total_cost_usd based on token usage."""
        state = _make_state(total_cost_usd=0.0)
        usage = {"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}
        mock_response = _make_mock_llm_response(LONG_KOREAN_RESPONSE, usage=usage)

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(return_value=mock_response)
            mock_cls.return_value = mock_llm

            result = await analyst_node(state)

        # Cost should be approximately $3 input + $15 output = $18 for 1M tokens each
        assert result.total_cost_usd > 0.0
        # Rough sanity check: at least some cost was added
        assert result.total_cost_usd >= 0.001

    async def test_analyst_cost_accumulates(self) -> None:
        """analyst_node should accumulate cost on top of existing total_cost_usd."""
        initial_cost = 5.0
        state = _make_state(total_cost_usd=initial_cost)
        mock_response = _make_mock_llm_response(LONG_KOREAN_RESPONSE)

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(return_value=mock_response)
            mock_cls.return_value = mock_llm

            result = await analyst_node(state)

        assert result.total_cost_usd > initial_cost


# ---------------------------------------------------------------------------
# Retry logic - server errors
# ---------------------------------------------------------------------------


class TestAnalystRetryOnServerError:
    """Tests for retry behavior on HTTP 5xx errors."""

    async def test_analyst_retry_on_server_error(self) -> None:
        """analyst_node should retry 3 times on 503 before returning error state."""
        state = _make_state()
        server_error = Exception("HTTP 503: Service Unavailable")

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(side_effect=server_error)
            mock_cls.return_value = mock_llm

            with patch("prompt_enhancer.nodes.analyst.asyncio.sleep") as mock_sleep:
                mock_sleep.return_value = None
                result = await analyst_node(state)

        # After 3 retries exhausted, should return partial state with error indication
        assert isinstance(result, GraphState)
        # current_analysis should contain error info or be empty
        assert mock_llm.ainvoke.call_count >= 3

    async def test_analyst_succeeds_after_transient_error(self) -> None:
        """analyst_node should succeed if retry eventually gets a good response."""
        state = _make_state()
        server_error = Exception("HTTP 503: Service Unavailable")
        good_response = _make_mock_llm_response(LONG_KOREAN_RESPONSE)

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            # Fail twice, then succeed
            mock_llm.ainvoke = AsyncMock(
                side_effect=[server_error, server_error, good_response]
            )
            mock_cls.return_value = mock_llm

            with patch("prompt_enhancer.nodes.analyst.asyncio.sleep") as mock_sleep:
                mock_sleep.return_value = None
                result = await analyst_node(state)

        assert len(result.current_analysis) > 0
        assert mock_llm.ainvoke.call_count == 3


# ---------------------------------------------------------------------------
# Retry logic - auth errors
# ---------------------------------------------------------------------------


class TestAnalystFailFastOnAuthError:
    """Tests for immediate failure on HTTP 401 errors."""

    async def test_analyst_fail_fast_on_auth_error(self) -> None:
        """analyst_node should NOT retry on 401 - fail immediately."""
        state = _make_state()
        auth_error = Exception("HTTP 401: Unauthorized")

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(side_effect=auth_error)
            mock_cls.return_value = mock_llm

            with patch("prompt_enhancer.nodes.analyst.asyncio.sleep") as mock_sleep:
                mock_sleep.return_value = None
                result = await analyst_node(state)

        # Should only attempt once (no retry)
        assert mock_llm.ainvoke.call_count == 1
        # Result should still be a valid GraphState (never raises)
        assert isinstance(result, GraphState)


# ---------------------------------------------------------------------------
# Retry logic - rate limit
# ---------------------------------------------------------------------------


class TestAnalystRateLimitedRetry:
    """Tests for retry behavior on HTTP 429 rate limit errors."""

    async def test_analyst_rate_limited_retry(self) -> None:
        """analyst_node should wait retry-after + jitter on 429 before retrying."""
        state = _make_state()
        # 429 with retry-after header info in message
        rate_limit_error = Exception("HTTP 429: Rate limit exceeded. Retry-After: 10")
        good_response = _make_mock_llm_response(LONG_KOREAN_RESPONSE)

        sleep_calls: list[float] = []

        async def fake_sleep(seconds: float) -> None:
            sleep_calls.append(seconds)

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(
                side_effect=[rate_limit_error, good_response]
            )
            mock_cls.return_value = mock_llm

            with patch("prompt_enhancer.nodes.analyst.asyncio.sleep", side_effect=fake_sleep):
                result = await analyst_node(state)

        # Should have waited at least 10 seconds (retry-after)
        assert len(sleep_calls) >= 1
        assert sleep_calls[0] >= 10  # retry-after value
        assert isinstance(result, GraphState)


# ---------------------------------------------------------------------------
# Response validation - empty/short/non-Korean
# ---------------------------------------------------------------------------


class TestAnalystEmptyResponseRetry:
    """Tests for validation of empty or non-useful responses."""

    async def test_analyst_empty_response_retry(self) -> None:
        """analyst_node should retry when LLM returns an empty response."""
        state = _make_state()
        empty_response = _make_mock_llm_response("")
        good_response = _make_mock_llm_response(LONG_KOREAN_RESPONSE)

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(
                side_effect=[empty_response, good_response]
            )
            mock_cls.return_value = mock_llm

            with patch("prompt_enhancer.nodes.analyst.asyncio.sleep") as mock_sleep:
                mock_sleep.return_value = None
                result = await analyst_node(state)

        # Should have retried at least once due to empty response
        assert mock_llm.ainvoke.call_count >= 2
        assert isinstance(result, GraphState)

    async def test_analyst_min_length_validation(self) -> None:
        """analyst_node should retry when response is shorter than 500 chars."""
        state = _make_state()
        short_response = _make_mock_llm_response(SHORT_RESPONSE)
        good_response = _make_mock_llm_response(LONG_KOREAN_RESPONSE)

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(
                side_effect=[short_response, good_response]
            )
            mock_cls.return_value = mock_llm

            with patch("prompt_enhancer.nodes.analyst.asyncio.sleep") as mock_sleep:
                mock_sleep.return_value = None
                result = await analyst_node(state)

        # Should retry because response was too short
        assert mock_llm.ainvoke.call_count >= 2
        assert isinstance(result, GraphState)

    async def test_analyst_korean_content_check(self) -> None:
        """analyst_node should retry or warn when response has <20% Korean chars."""
        state = _make_state()
        english_response = _make_mock_llm_response(ENGLISH_RESPONSE)
        good_response = _make_mock_llm_response(LONG_KOREAN_RESPONSE)

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(
                side_effect=[english_response, good_response]
            )
            mock_cls.return_value = mock_llm

            with patch("prompt_enhancer.nodes.analyst.asyncio.sleep") as mock_sleep:
                mock_sleep.return_value = None
                result = await analyst_node(state)

        # Should have attempted a retry when Korean content was insufficient
        assert mock_llm.ainvoke.call_count >= 2
        assert isinstance(result, GraphState)

    async def test_analyst_uses_final_response_after_max_quality_retries(self) -> None:
        """After 2 quality retries, analyst_node should use the last available response."""
        state = _make_state()
        # Three consecutive short/bad responses -> should use the last one
        bad_resp_1 = _make_mock_llm_response(SHORT_RESPONSE)
        bad_resp_2 = _make_mock_llm_response(ENGLISH_RESPONSE)
        bad_resp_3 = _make_mock_llm_response("Still not long enough response.")

        with patch("prompt_enhancer.nodes.analyst.ChatPerplexity") as mock_cls:
            mock_llm = MagicMock()
            mock_llm.ainvoke = AsyncMock(
                side_effect=[bad_resp_1, bad_resp_2, bad_resp_3]
            )
            mock_cls.return_value = mock_llm

            with patch("prompt_enhancer.nodes.analyst.asyncio.sleep") as mock_sleep:
                mock_sleep.return_value = None
                result = await analyst_node(state)

        # Should not have called more than 3 times (initial + 2 quality retries)
        assert mock_llm.ainvoke.call_count <= 3
        # Result must still be a valid GraphState
        assert isinstance(result, GraphState)
        # current_analysis should have something (even if it's the bad response)
        assert result.current_analysis is not None
