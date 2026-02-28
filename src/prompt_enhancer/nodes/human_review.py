"""Human-in-the-loop review node for prompt approval/rejection.

Uses LangGraph interrupt() to pause execution and wait for human input.
Supports auto-approve mode (--auto-approve flag) and 30-minute timeout.
"""

from __future__ import annotations

import logging
from typing import Any

from langgraph.types import interrupt

from prompt_enhancer.state import FailureRecord, GraphState

logger = logging.getLogger(__name__)

# Timeout configuration
REVIEW_TIMEOUT_SECONDS = 1800  # 30 minutes
_PROMPT_PREVIEW_LENGTH = 500  # Characters to show in review preview

# Auto-approve flag (can be overridden in tests or CLI)
AUTO_APPROVE: bool = False

# Decision constants
_DECISION_APPROVE = "approve"
_DECISION_REJECT = "reject"
_DECISION_TIMEOUT = "timeout"


def _format_review_prompt(state: GraphState) -> str:
    """Format a human-readable review prompt showing diff and scores.

    Args:
        state: Current graph state with current and optimized prompts.

    Returns:
        Formatted review text for human consumption.
    """
    current = state.current_prompt
    new = state.optimized_prompt or "(no optimized prompt)"

    current_score = (
        state.current_critique.overall_score
        if state.current_critique
        else "N/A"
    )

    ab_margin = (
        f"{state.ab_result.margin:+.2f}"
        if state.ab_result
        else "N/A"
    )

    lines = [
        "=" * 60,
        "HUMAN REVIEW REQUIRED",
        "=" * 60,
        f"Stock: {state.stock_name}",
        f"Iteration: {state.iteration}",
        f"Current Score: {current_score}",
        f"A/B Margin: {ab_margin}",
        "",
        "--- CURRENT PROMPT ---",
        current[:_PROMPT_PREVIEW_LENGTH] + (
            "..." if len(current) > _PROMPT_PREVIEW_LENGTH else ""
        ),
        "",
        "--- NEW PROMPT ---",
        new[:_PROMPT_PREVIEW_LENGTH] + (
            "..." if len(new) > _PROMPT_PREVIEW_LENGTH else ""
        ),
        "",
        "Enter 'approve' or 'reject':",
    ]
    return "\n".join(lines)


async def human_review_node(state: GraphState) -> GraphState:
    """LangGraph node: pause execution for human approval/rejection.

    In auto-approve mode: skip interrupt and return approved state.
    In normal mode: call interrupt() to pause graph, wait for human input.
    On timeout: record human_reject failure and continue.

    Args:
        state: Current GraphState with optimized_prompt and ab_result.

    Returns:
        Updated GraphState reflecting human decision.
    """
    # Auto-approve mode: skip human checkpoint entirely
    if AUTO_APPROVE:
        logger.info("Auto-approve mode: skipping human checkpoint.")
        return state

    # Format review context for human
    review_text = _format_review_prompt(state)
    logger.info("Pausing for human review. Stock: %s, Iteration: %d",
                state.stock_name, state.iteration)

    # Use LangGraph interrupt() to pause graph execution
    # The interrupt payload is shown to the human; their response resumes the graph
    human_response: Any = interrupt({
        "message": review_text,
        "timeout_seconds": REVIEW_TIMEOUT_SECONDS,
        "options": [_DECISION_APPROVE, _DECISION_REJECT],
    })

    # Parse human response
    if isinstance(human_response, dict):
        decision = human_response.get("decision", _DECISION_REJECT)
    elif isinstance(human_response, str):
        decision = human_response.lower().strip()
    else:
        decision = _DECISION_REJECT

    logger.info("Human review decision: '%s'", decision)

    # Handle timeout
    if decision == _DECISION_TIMEOUT or decision not in (_DECISION_APPROVE, _DECISION_REJECT):
        logger.warning("Human review timeout or invalid response. Auto-rejecting.")
        decision = _DECISION_REJECT

    if decision == _DECISION_APPROVE:
        logger.info("Human approved prompt change.")
        return state

    # Human rejected or timed out: record failure
    reject_record = FailureRecord(
        change_description=(
            (state.optimized_prompt or "")[:100]
        ),
        failure_reason="human_reject",
        iteration=state.iteration,
        details=f"Human decision: {decision}",
    )

    logger.info("Human rejected: recording failure.")
    return state.model_copy(update={
        "failure_history": [*state.failure_history, reject_record],
    })
