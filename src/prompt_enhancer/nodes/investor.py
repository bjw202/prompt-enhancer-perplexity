"""Investor node: evaluates analysis quality using OpenAI with structured output."""

from __future__ import annotations

import logging

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from prompt_enhancer.prompts.investor_prompt import INVESTOR_SYSTEM_PROMPT
from prompt_enhancer.state import Critique, GraphState

logger = logging.getLogger(__name__)

# Model configuration
_MODEL_ID = "gpt-4o"
_MAX_RETRIES = 2  # Total attempts = 1 initial + 2 retries = 3

# Cost estimation constants (USD per token)
# gpt-4o: ~$5/1M input tokens, ~$15/1M output tokens
_COST_PER_INPUT_TOKEN = 5.0 / 1_000_000
_COST_PER_OUTPUT_TOKEN = 15.0 / 1_000_000

# Approximate token counts for cost estimation when usage metadata unavailable
_APPROX_INPUT_TOKENS = 1500
_APPROX_OUTPUT_TOKENS = 300


def _estimate_cost(input_tokens: int, output_tokens: int) -> float:
    """Estimate API cost in USD for a single call.

    Args:
        input_tokens: Number of input tokens consumed.
        output_tokens: Number of output tokens generated.

    Returns:
        Estimated cost in USD.
    """
    return (
        input_tokens * _COST_PER_INPUT_TOKEN
        + output_tokens * _COST_PER_OUTPUT_TOKEN
    )


def _build_human_message(state: GraphState) -> str:
    """Construct the human message content for the investor evaluation.

    Args:
        state: Current graph state with analysis and prompt to evaluate.

    Returns:
        Formatted human message string.
    """
    analysis_text = state.current_analysis if state.current_analysis else "(분석 없음)"
    return (
        f"다음 한국 주식 분석 리포트를 평가해 주세요. 종목: {state.stock_name}\n\n"
        f"이 분석은 Perplexity sonar-pro가 한국어로 작성한 스윙 트레이더용 리포트입니다.\n\n"
        f"## 현재 사용된 프롬프트\n\n{state.current_prompt}\n\n"
        f"## 평가할 분석 리포트\n\n{analysis_text}"
    )


async def investor_node(state: GraphState) -> GraphState:
    """Evaluate the current analysis using Claude as a structured Critique.

    This node:
    1. Calls Claude claude-sonnet-4 with with_structured_output(Critique).
    2. Retries up to _MAX_RETRIES times on parse failure.
    3. Returns partial state (current_critique=None) if all attempts fail.
    4. Updates best_score and best_prompt if the current score is higher.
    5. Adds estimated API cost to total_cost_usd.

    Args:
        state: Current GraphState with current_analysis and current_prompt.

    Returns:
        Updated GraphState with current_critique, best_score, and cost updates.
    """
    llm = ChatOpenAI(model=_MODEL_ID)
    structured_llm = llm.with_structured_output(Critique)

    messages = [
        SystemMessage(content=INVESTOR_SYSTEM_PROMPT),
        HumanMessage(content=_build_human_message(state)),
    ]

    critique: Critique | None = None
    last_error: Exception | None = None

    for attempt in range(_MAX_RETRIES + 1):
        try:
            raw_result = await structured_llm.ainvoke(messages)
            critique = raw_result if isinstance(raw_result, Critique) else None
            break
        except Exception as exc:
            last_error = exc
            logger.warning(
                "Investor node attempt %d/%d failed: %s",
                attempt + 1,
                _MAX_RETRIES + 1,
                exc,
            )
            if attempt < _MAX_RETRIES:
                # Add retry context to messages for re-prompting
                messages = [
                    SystemMessage(content=INVESTOR_SYSTEM_PROMPT),
                    HumanMessage(content=_build_human_message(state)),
                    HumanMessage(
                        content=(
                            f"Previous attempt failed with: {exc}. "
                            "Please respond with a valid structured Critique."
                        )
                    ),
                ]

    if critique is None:
        logger.error(
            "Investor node failed after %d attempts. Last error: %s",
            _MAX_RETRIES + 1,
            last_error,
        )
        # Return partial state without crashing
        estimated_cost = _estimate_cost(
            _APPROX_INPUT_TOKENS * (_MAX_RETRIES + 1),
            0,
        )
        return state.model_copy(
            update={
                "current_critique": None,
                "total_cost_usd": state.total_cost_usd + estimated_cost,
            }
        )

    # Update best score tracking
    current_score = critique.overall_score
    updates: dict[str, object] = {
        "current_critique": critique,
        "total_cost_usd": state.total_cost_usd + _estimate_cost(
            _APPROX_INPUT_TOKENS, _APPROX_OUTPUT_TOKENS
        ),
    }

    if current_score > state.best_score:
        updates["best_score"] = current_score
        updates["best_prompt"] = state.current_prompt

    return state.model_copy(update=updates)
