"""Guardian node: two-layer quality gate for prompt changes.

Layer 1: Python invariant checks (free, no LLM)
Layer 2: LLM semantic drift detection (paid, only if Layer 1 passes)
"""

from __future__ import annotations

import logging
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from prompt_enhancer.prompts.guardian_prompt import (
    GUARDIAN_SYSTEM_PROMPT,
    build_guardian_user_message,
)
from prompt_enhancer.state import FailureRecord, GraphState, GuardianVerdict

logger = logging.getLogger(__name__)

# Layer 1 constants
# These are checked as section header markers (must appear in ## header lines)
REQUIRED_SECTION_HEADERS = [
    "Executive Summary",
    "0단계",
    "1단계",
    "2단계",
    "3단계",
    "5단계",
    "6단계",
]
MIN_LENGTH_RATIO = 0.80  # 80% of original
MAX_LENGTH_RATIO = 1.20  # 120% of original

KOREAN_KEYWORDS = ["한국", "KOSPI", "KST", "KRX", "한국어"]
MIN_KOREAN_KEYWORDS = 2

# Perplexity API character limit
MAX_PROMPT_CHARS = 1500

# Consecutive rejection threshold for human checkpoint
CONSECUTIVE_REJECT_THRESHOLD = 3


# ---------------------------------------------------------------------------
# Layer 1: Python Invariant Checks
# ---------------------------------------------------------------------------


def check_section_count(original: str, modified: str) -> tuple[bool, str]:  # noqa: ARG001
    """Check that all 7 required section headers are present in modified prompt.

    Headers are only checked within '## ...' header lines to avoid
    false positives from checklist items or body text.

    Args:
        original: The original prompt text (kept for API consistency with other checks).
        modified: The modified prompt to validate.

    Returns:
        Tuple of (passed, error_message). Error message is empty if passed.
    """
    # Extract only lines that start with ## (section headers)
    header_lines = "\n".join(
        line for line in modified.splitlines() if line.startswith("##")
    )

    missing = []
    for header in REQUIRED_SECTION_HEADERS:
        if header not in header_lines:
            missing.append(header)

    if missing:
        return False, f"Missing required sections: {', '.join(missing)}"
    return True, ""


def check_output_rules(original: str, modified: str) -> tuple[bool, str]:
    """Check that the 출력 규칙 section is preserved in modified prompt.

    Args:
        original: The original prompt text.
        modified: The modified prompt to validate.

    Returns:
        Tuple of (passed, error_message). Error message is empty if passed.
    """
    output_rules_marker = "출력 규칙"

    if output_rules_marker in original and output_rules_marker not in modified:
        return False, "The '출력 규칙' (output rules) section has been removed."
    return True, ""


def check_length_range(original: str, modified: str) -> tuple[bool, str]:
    """Check that modified prompt is within 80-120% of original character length.

    Args:
        original: The original prompt text.
        modified: The modified prompt to validate.

    Returns:
        Tuple of (passed, error_message). Error message is empty if passed.
    """
    original_len = len(original)
    modified_len = len(modified)

    if original_len == 0:
        return True, ""

    ratio = modified_len / original_len

    if ratio < MIN_LENGTH_RATIO:
        return (
            False,
            f"Modified prompt is too short: {modified_len} chars is "
            f"{ratio * 100:.1f}% of original {original_len} chars. "
            f"Must be at least 80% (>= {int(original_len * MIN_LENGTH_RATIO)} chars).",
        )

    if ratio > MAX_LENGTH_RATIO:
        return (
            False,
            f"Modified prompt is too long: {modified_len} chars is "
            f"{ratio * 100:.1f}% of original {original_len} chars. "
            f"Must be at most 120% (<= {int(original_len * MAX_LENGTH_RATIO)} chars).",
        )

    return True, ""


def check_korean_keywords(modified: str) -> tuple[bool, str]:
    """Check that at least 2 Korean market keywords are present.

    Required keywords: 한국, KOSPI, KST, KRX, 한국어

    Args:
        modified: The modified prompt to validate.

    Returns:
        Tuple of (passed, error_message). Error message is empty if passed.
    """
    found = [kw for kw in KOREAN_KEYWORDS if kw in modified]

    if len(found) < MIN_KOREAN_KEYWORDS:
        missing = [kw for kw in KOREAN_KEYWORDS if kw not in found]
        return (
            False,
            f"Only {len(found)} Korean market keyword(s) found "
            f"(need at least {MIN_KOREAN_KEYWORDS}). "
            f"Missing from: {', '.join(missing)}. "
            f"Required keywords: {', '.join(KOREAN_KEYWORDS)}.",
        )
    return True, ""


def check_korean_headers(modified: str) -> tuple[bool, str]:
    """Check that Korean section headers with ## + emoji pattern are present.

    Args:
        modified: The modified prompt to validate.

    Returns:
        Tuple of (passed, error_message). Error message is empty if passed.
    """
    # Match lines like: ## 🔥 ... or ## 📦 ... (## followed by space and emoji)
    # Emoji Unicode ranges: many emoji are in ranges like U+1F300-U+1FFFF
    korean_header_pattern = re.compile(
        r"^##\s+[\U00010000-\U0010FFFF\u2600-\u27FF]",
        re.MULTILINE,
    )

    matches = korean_header_pattern.findall(modified)
    if len(matches) < 1:
        return (
            False,
            "No Korean section headers with '## <emoji>' pattern found. "
            "Required format: '## emoji 단계: name'",
        )
    return True, ""


def check_max_chars(modified: str) -> tuple[bool, str]:
    """Check that the modified prompt does not exceed Perplexity's character limit.

    Args:
        modified: The modified prompt to validate.

    Returns:
        Tuple of (passed, error_message). Error message is empty if passed.
    """
    char_count = len(modified)
    if char_count > MAX_PROMPT_CHARS:
        return (
            False,
            f"Prompt exceeds Perplexity {MAX_PROMPT_CHARS}-char limit: "
            f"{char_count} chars. "
            f"Reduce by {char_count - MAX_PROMPT_CHARS} chars.",
        )
    return True, ""


def check_prohibited_list(original: str, modified: str) -> tuple[bool, str]:
    """Check that the 금지 (prohibited) list has not been removed or significantly weakened.

    Args:
        original: The original prompt text.
        modified: The modified prompt to validate.

    Returns:
        Tuple of (passed, error_message). Error message is empty if passed.
    """
    prohibited_marker = "금지"

    if prohibited_marker not in original:
        # Original had no prohibition list; nothing to enforce
        return True, ""

    if prohibited_marker not in modified:
        return (
            False,
            "The '금지' (prohibited) list has been removed from the modified prompt. "
            "This is a required safety constraint.",
        )

    return True, ""


def _run_layer1_checks(original: str, modified: str) -> list[tuple[bool, str]]:
    """Run all Layer 1 invariant checks.

    Args:
        original: Original prompt text.
        modified: Modified prompt text to validate.

    Returns:
        List of (passed, message) tuples for each check.
    """
    return [
        check_section_count(original, modified),
        check_output_rules(original, modified),
        check_length_range(original, modified),
        check_max_chars(modified),
        check_korean_keywords(modified),
        check_korean_headers(modified),
        check_prohibited_list(original, modified),
    ]


# ---------------------------------------------------------------------------
# Guardian Node
# ---------------------------------------------------------------------------


async def guardian_node(state: GraphState) -> GraphState:
    """LangGraph node: two-layer quality gate for prompt changes.

    Layer 1 (free): Python invariant checks - if any fail, immediately REJECT.
    Layer 2 (paid): LLM semantic drift check - only if Layer 1 passes.

    Args:
        state: Current GraphState with optimized_prompt populated.

    Returns:
        Updated GraphState with guardian_verdict, consecutive_guardian_rejects,
        and potentially a new FailureRecord in failure_history.
    """
    original_prompt = state.current_prompt
    modified_prompt = state.optimized_prompt or ""

    # --- Layer 1: Python Invariant Checks ---
    layer1_results = _run_layer1_checks(original_prompt, modified_prompt)
    layer1_failures = [(passed, msg) for passed, msg in layer1_results if not passed]

    if layer1_failures:
        violations = [msg for _, msg in layer1_failures]
        verdict = GuardianVerdict(
            verdict="REJECT",
            violations=violations,
            rationale=(
                f"Layer 1 invariant checks failed ({len(layer1_failures)} violation(s)). "
                "Layer 2 LLM check was skipped."
            ),
        )
        logger.info("Guardian Layer 1 REJECT: %d violations.", len(layer1_failures))
        return _apply_verdict(state, verdict)

    logger.info("Guardian Layer 1 PASS. Proceeding to Layer 2 LLM check.")

    # --- Layer 2: LLM Semantic Drift Check ---
    llm = ChatOpenAI(model="gpt-4o")
    structured_llm = llm.with_structured_output(GuardianVerdict)

    system_msg = SystemMessage(content=GUARDIAN_SYSTEM_PROMPT)
    user_content = build_guardian_user_message(original_prompt, modified_prompt)
    human_msg = HumanMessage(content=user_content)

    llm_result: Any = await structured_llm.ainvoke([system_msg, human_msg])
    llm_verdict: GuardianVerdict = (
        GuardianVerdict.model_validate(llm_result)
        if isinstance(llm_result, dict)
        else llm_result
    )
    logger.info("Guardian Layer 2 verdict: %s", llm_verdict.verdict)

    return _apply_verdict(state, llm_verdict)


def _apply_verdict(state: GraphState, verdict: GuardianVerdict) -> GraphState:
    """Apply guardian verdict to state, updating counters and failure history.

    Args:
        state: Current GraphState.
        verdict: The GuardianVerdict to apply.

    Returns:
        Updated GraphState with verdict applied.
    """
    updates: dict[str, Any] = {"guardian_verdict": verdict}

    if verdict.verdict == "APPROVE":
        # Reset consecutive rejection counter on approval
        updates["consecutive_guardian_rejects"] = 0
        logger.info("Guardian APPROVE: consecutive reject counter reset to 0.")

    else:
        # Increment consecutive rejection counter
        new_reject_count = state.consecutive_guardian_rejects + 1
        updates["consecutive_guardian_rejects"] = new_reject_count

        if new_reject_count >= CONSECUTIVE_REJECT_THRESHOLD:
            logger.warning(
                "Guardian: %d consecutive rejections. Human checkpoint recommended.",
                new_reject_count,
            )

        # Create failure record
        new_record = FailureRecord(
            change_description=(
                state.optimized_prompt[:100] if state.optimized_prompt else "Unknown change"
            ),
            failure_reason="guardian_reject",
            iteration=state.iteration,
            details=(
                "; ".join(verdict.violations[:3]) if verdict.violations else verdict.rationale
            ),
        )
        updates["failure_history"] = [*state.failure_history, new_record]
        logger.info(
            "Guardian REJECT: consecutive_rejects=%d, failure_record created.",
            new_reject_count,
        )

    return state.model_copy(update=updates)
