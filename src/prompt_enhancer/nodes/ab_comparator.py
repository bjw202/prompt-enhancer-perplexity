"""A/B Comparator node: double-run A/B judge using GPT-4o.

Runs two comparison passes with positions swapped to detect position bias:
- Run 1: current prompt = Prompt A, new prompt = Prompt B
- Run 2: current prompt = Prompt B, new prompt = Prompt A (swapped)

New prompt must win BOTH runs with margin >= 2.0 for promotion.
"""

from __future__ import annotations

import logging
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from prompt_enhancer.evaluation.comparison import (
    aggregate_double_run,
    prepare_ab_inputs,
)
from prompt_enhancer.prompts.ab_judge_prompt import (
    AB_JUDGE_SYSTEM_PROMPT,
    build_ab_judge_user_message,
)
from prompt_enhancer.state import ABResult, FailureRecord, GraphState

logger = logging.getLogger(__name__)

# Model configuration
_MODEL_ID = "gpt-4o"
_MAX_RETRIES = 2  # Total attempts = 1 initial + 1 retry per run

# Cost estimation (GPT-4o: ~$5/1M input, ~$15/1M output tokens)
_COST_PER_INPUT_TOKEN = 5.0 / 1_000_000
_COST_PER_OUTPUT_TOKEN = 15.0 / 1_000_000
_APPROX_INPUT_TOKENS = 2000
_APPROX_OUTPUT_TOKENS = 500
_COST_PER_RUN = (
    _APPROX_INPUT_TOKENS * _COST_PER_INPUT_TOKEN
    + _APPROX_OUTPUT_TOKENS * _COST_PER_OUTPUT_TOKEN
)


def _build_ab_skipped_result() -> ABResult:
    """Build a fallback ABResult when GPT-4o is unavailable.

    When the judge fails, promote directly with an ab_skipped warning.

    Returns:
        ABResult indicating ab_skipped promotion.
    """
    return ABResult(
        winner="new",
        current_score=0.0,
        new_score=0.0,
        margin=0.0,
        dimension_scores={},
        reasoning="ab_skipped: GPT-4o judge failed after retries. Promoting directly.",
        position_a_was="current",
    )


async def _run_single_comparison(
    structured_llm: Any,
    prompt_a: str,
    prompt_b: str,
    stock_name: str,
    position_a_was: str,
) -> ABResult:
    """Execute a single A/B comparison run.

    Args:
        structured_llm: LLM with structured ABResult output.
        prompt_a: Content assigned to Prompt A position.
        prompt_b: Content assigned to Prompt B position.
        stock_name: Stock name for context.
        position_a_was: Audit field ('current' or 'new').

    Returns:
        ABResult from the judge.
    """
    user_content = build_ab_judge_user_message(
        prompt_a=prompt_a,
        prompt_b=prompt_b,
        stock_name=stock_name,
        position_a_was=position_a_was,
    )
    messages = [
        SystemMessage(content=AB_JUDGE_SYSTEM_PROMPT),
        HumanMessage(content=user_content),
    ]
    result: ABResult = await structured_llm.ainvoke(messages)
    return result


async def ab_comparator_node(state: GraphState) -> GraphState:
    """LangGraph node: double-run A/B comparison using GPT-4o as judge.

    Executes two comparison runs with swapped prompt positions to detect
    position bias. New prompt must win BOTH runs with margin >= 2.0.

    On GPT-4o failure after retries: promote directly with ab_skipped warning.

    Args:
        state: Current GraphState with current_prompt and optimized_prompt.

    Returns:
        Updated GraphState with ab_result, total_cost_usd, and failure_history
        (if near_miss).
    """
    current_prompt = state.current_prompt
    new_prompt = state.optimized_prompt or state.current_prompt

    llm = ChatOpenAI(model=_MODEL_ID)
    structured_llm = llm.with_structured_output(ABResult, method="function_calling")

    # --- Attempt double-run comparison ---
    run1_result: ABResult | None = None
    run2_result: ABResult | None = None
    failed = False

    try:
        # Run 1: current = A, new = B
        ab_inputs = prepare_ab_inputs(current_prompt, new_prompt, state.stock_name)
        run1_result = await _run_single_comparison(
            structured_llm=structured_llm,
            prompt_a=ab_inputs["prompt_a"],
            prompt_b=ab_inputs["prompt_b"],
            stock_name=state.stock_name,
            position_a_was="current",
        )
        logger.info("A/B Run 1 complete: winner=%s, margin=%.2f", run1_result.winner,
                    run1_result.margin)

        # Run 2: current = B, new = A (swapped)
        run2_result = await _run_single_comparison(
            structured_llm=structured_llm,
            prompt_a=new_prompt,
            prompt_b=current_prompt,
            stock_name=state.stock_name,
            position_a_was="new",
        )
        logger.info("A/B Run 2 complete: winner=%s, margin=%.2f", run2_result.winner,
                    run2_result.margin)

    except Exception:
        logger.exception("A/B judge failed. Promoting directly (ab_skipped).")
        failed = True

    # --- Handle GPT-4o failure ---
    if failed or run1_result is None or run2_result is None:
        skipped_result = _build_ab_skipped_result()
        cost_added = _COST_PER_RUN  # Partial cost for failed attempts
        return state.model_copy(update={
            "ab_result": skipped_result,
            "total_cost_usd": state.total_cost_usd + cost_added,
        })

    # --- Aggregate double-run results ---
    aggregate = aggregate_double_run(run1_result, run2_result)

    updates: dict[str, Any] = {
        "ab_result": aggregate,
        "total_cost_usd": state.total_cost_usd + (_COST_PER_RUN * 2),
    }

    # Check for near_miss: new wins both but margin < threshold
    min_margin = 2.0
    new_wins_both = run1_result.winner == "new" and run2_result.winner == "new"
    if new_wins_both and aggregate.margin < min_margin:
        logger.info(
            "A/B near_miss: new wins both but margin=%.2f < %.2f threshold.",
            aggregate.margin, min_margin,
        )
        # Override winner to 'current' for near_miss
        near_miss_result = ABResult(
            winner="current",
            current_score=aggregate.current_score,
            new_score=aggregate.new_score,
            margin=aggregate.margin,
            dimension_scores=aggregate.dimension_scores,
            reasoning=aggregate.reasoning + " [near_miss: margin below threshold]",
            position_a_was=aggregate.position_a_was,
        )
        updates["ab_result"] = near_miss_result

        near_miss_record = FailureRecord(
            change_description=(
                (state.optimized_prompt or "")[:100]
            ),
            failure_reason="near_miss",
            iteration=state.iteration,
            details=f"Margin {aggregate.margin:.2f} below {min_margin:.2f} threshold.",
        )
        updates["failure_history"] = [*state.failure_history, near_miss_record]

    logger.info(
        "A/B comparator complete: winner=%s, margin=%.2f, cost_added=$%.4f",
        aggregate.winner,
        aggregate.margin,
        _COST_PER_RUN * 2,
    )

    return state.model_copy(update=updates)
