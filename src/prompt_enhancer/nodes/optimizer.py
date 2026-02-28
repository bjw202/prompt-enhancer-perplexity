"""Optimizer node: improves the current prompt based on Investigator critique."""

from __future__ import annotations

import logging
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from prompt_enhancer.prompts.optimizer_prompt import (
    OPTIMIZER_SYSTEM_PROMPT,
    build_optimizer_user_message,
)
from prompt_enhancer.state import FailureRecord, GraphState

logger = logging.getLogger(__name__)

# Constants
MAX_LINES = 60  # Line limit; MAX_PROMPT_CHARS is the primary char constraint
MAX_PROMPT_CHARS = 1500  # Perplexity API character limit (hard ceiling)
MIN_LENGTH_RATIO = 0.80  # Reject output < 80% of original (matches guardian Layer 1)
MAX_LENGTH_RATIO = 1.20  # Trim output > 120% of original (matches guardian Layer 1)
MAX_RETRIES = 2  # Max retries for parse failures
MAX_FAILURE_HISTORY = 5  # Only inject last N failures


class ChangeLogEntry(BaseModel):
    """A single entry in the optimizer change log."""

    change: str = Field(..., description="Description of the change made")
    reason: str = Field(..., description="Reason for the change")


class OptimizerResponse(BaseModel):
    """Structured output from the Optimizer LLM."""

    optimized_prompt: str = Field(..., description="Complete improved prompt text")
    change_log: list[ChangeLogEntry] = Field(
        default_factory=list,
        description="List of change/reason entries documenting modifications",
    )


def _build_failure_history_summary(failure_history: list[FailureRecord]) -> str:
    """Build a concise summary of recent failures for injection into optimizer context.

    Args:
        failure_history: List of FailureRecord objects from GraphState.

    Returns:
        Formatted string summary of recent failures, or empty string if none.
    """
    if not failure_history:
        return ""

    recent = failure_history[-MAX_FAILURE_HISTORY:]
    lines = []
    for i, record in enumerate(recent, 1):
        line = (
            f"  {i}. [{record.failure_reason}] Iteration {record.iteration}: "
            f"{record.change_description}"
        )
        if record.details:
            line += f" — {record.details}"
        lines.append(line)

    return "\n".join(lines)


def _trim_to_max_lines(text: str, original_length: int = 0, max_lines: int = MAX_LINES) -> str:
    """Trim text to at most max_lines lines, then enforce character limits.

    Enforces two char limits (whichever is smaller):
    - MAX_PROMPT_CHARS: hard Perplexity API ceiling
    - original_length * MAX_LENGTH_RATIO: guardian Layer 1 ceiling (120% of original)

    Args:
        text: Input text to trim.
        original_length: Character count of the original prompt (0 = skip ratio check).
        max_lines: Maximum allowed number of lines.

    Returns:
        Text trimmed to max_lines lines and character ceiling if needed.
    """
    lines = text.splitlines()
    if len(lines) > max_lines:
        text = "\n".join(lines[:max_lines])
    max_chars = MAX_PROMPT_CHARS
    if original_length > 0:
        max_chars = min(MAX_PROMPT_CHARS, int(original_length * MAX_LENGTH_RATIO))
    if len(text) > max_chars:
        text = text[:max_chars]
    return text


def _build_messages(
    current_prompt: str,
    improvement_priorities: list[str],
    weaknesses: list[str],
    failure_history_summary: str,
) -> list[SystemMessage | HumanMessage]:
    """Build the message list for the optimizer LLM call.

    Args:
        current_prompt: The current prompt text.
        improvement_priorities: Priority improvements from critique.
        weaknesses: Identified weaknesses from critique.
        failure_history_summary: Summary of recent failures.

    Returns:
        List of LangChain messages.
    """
    system_msg = SystemMessage(content=OPTIMIZER_SYSTEM_PROMPT)
    user_content = build_optimizer_user_message(
        current_prompt=current_prompt,
        improvement_priorities=improvement_priorities,
        weaknesses=weaknesses,
        failure_history_summary=failure_history_summary,
    )
    human_msg = HumanMessage(content=user_content)
    return [system_msg, human_msg]


async def optimizer_node(state: GraphState) -> GraphState:
    """LangGraph node: optimize the current prompt based on the Investigator critique.

    Calls ChatAnthropic with structured output to produce an improved prompt.
    Enforces:
    - 250-line maximum (self-trim if exceeded)
    - Minimum 50% of original length (retry once if violated)
    - Up to 2 retries on parse failure

    Args:
        state: Current GraphState with current_prompt and current_critique populated.

    Returns:
        Updated GraphState with optimized_prompt set.
    """
    critique = state.current_critique
    improvement_priorities: list[str] = []
    weaknesses: list[str] = []

    if critique is not None:
        improvement_priorities = critique.improvement_priorities
        weaknesses = critique.weaknesses

    failure_history_summary = _build_failure_history_summary(state.failure_history)
    original_length = len(state.current_prompt)
    min_acceptable_length = int(original_length * MIN_LENGTH_RATIO)

    messages = _build_messages(
        current_prompt=state.current_prompt,
        improvement_priorities=improvement_priorities,
        weaknesses=weaknesses,
        failure_history_summary=failure_history_summary,
    )

    llm = ChatOpenAI(model="gpt-4o")
    structured_llm = llm.with_structured_output(OptimizerResponse)

    optimized_prompt: str | None = None

    # Attempt with retries for parse failures and short-output rejection
    for attempt in range(MAX_RETRIES + 1):
        try:
            raw: Any = await structured_llm.ainvoke(messages)
            response: OptimizerResponse = (
                raw if isinstance(raw, OptimizerResponse)
                else OptimizerResponse.model_validate(raw)
            )
            candidate = response.optimized_prompt

            # Check minimum length (50% of original)
            if len(candidate) < min_acceptable_length:
                logger.warning(
                    "Optimizer output too short (%d chars < %d required). Retrying.",
                    len(candidate),
                    min_acceptable_length,
                )
                # Add a length correction note to messages and retry
                retry_msg = HumanMessage(
                    content=(
                        f"The previous output was too short ({len(candidate)} chars). "
                        f"The output must be at least {min_acceptable_length} characters "
                        f"({MIN_LENGTH_RATIO * 100:.0f}% of original {original_length} chars). "
                        "Please provide the COMPLETE prompt without truncation."
                    )
                )
                messages = [*messages, retry_msg]
                # Only continue retrying if we have attempts left
                if attempt < MAX_RETRIES:
                    continue
                # Last attempt: fall through and use the short candidate as-is

            # Enforce line maximum and 80-120% character range
            optimized_prompt = _trim_to_max_lines(candidate, original_length)
            break

        except Exception as exc:
            logger.warning(
                "Optimizer attempt %d/%d failed: %s",
                attempt + 1,
                MAX_RETRIES + 1,
                exc,
            )
            if attempt >= MAX_RETRIES:
                logger.exception(
                    "All optimizer attempts exhausted. "
                    "Falling back to original prompt."
                )
                optimized_prompt = state.current_prompt

    if optimized_prompt is None:
        logger.error("Optimizer produced no output. Using original prompt as fallback.")
        optimized_prompt = state.current_prompt

    logger.info(
        "Optimizer complete. Output: %d lines, %d chars.",
        len(optimized_prompt.splitlines()),
        len(optimized_prompt),
    )

    return state.model_copy(
        update={
            "optimized_prompt": optimized_prompt,
        }
    )
