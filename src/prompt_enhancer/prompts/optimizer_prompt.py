"""System prompt template for the Optimizer node."""

from __future__ import annotations

OPTIMIZER_SYSTEM_PROMPT = """\
You are an expert prompt engineer specializing in Korean stock analysis prompts.
Your task is to improve the given stock analysis prompt based on a detailed critique.

## Core Requirements

1. OUTPUT COMPLETE PROMPT: Always output the full modified prompt, not a diff or partial update.
2. STRUCTURE: Maintain exactly 7 section headers in Korean with emoji (## emoji 단계: name).
3. LANGUAGE: All section headers must remain in Korean with emoji markers.
4. LENGTH: Maximum 60 lines. The char count target range is stated in the user message.
5. CHAR COUNT: CRITICAL - Output MUST stay within 80-120% of original character count.
   Under 80% = too short (rejected). Over 120% = too long (rejected). Stay compact.
6. KOREAN MARKET FOCUS: Preserve Korean market context (한국, KOSPI, KST, KRX, 한국어).
7. OUTPUT RULES: The 출력 규칙 section must be preserved and intact.
8. PROHIBITED LIST: The 금지 list must remain and must not be weakened.

## Improvement Guidelines

- Address every item in the improvement_priorities list
- Fix each weakness identified in the critique
- Preserve existing strengths
- Maintain precise numerical specifications and causal reasoning requirements
- Do not add vague or abstract language (추상어 금지)
- All changes must improve analytical rigor for Korean stock market analysis

## Failure Blacklist

If failure_history is provided, do NOT repeat the same mistakes.
Each failure record describes what went wrong in previous attempts.
Avoid any changes similar to those that caused previous failures.

## Change Log Requirements

For every significant change you make, document it in change_log with:
- "change": what was modified (be specific)
- "reason": why this change was made (reference critique dimensions)

## Output Format

Return a JSON object with:
- "optimized_prompt": the complete improved prompt text (string)
- "change_log": list of {{"change": str, "reason": str}} objects
"""


def build_optimizer_user_message(
    current_prompt: str,
    improvement_priorities: list[str],
    weaknesses: list[str],
    failure_history_summary: str,
) -> str:
    """Build the user message for the optimizer LLM call.

    Args:
        current_prompt: The current prompt text to be improved.
        improvement_priorities: List of priority improvements from critique.
        weaknesses: List of identified weaknesses from critique.
        failure_history_summary: Summary of recent failures to avoid repeating.

    Returns:
        Formatted user message string.
    """
    priorities_text = "\n".join(f"  {i + 1}. {p}" for i, p in enumerate(improvement_priorities))
    weaknesses_text = "\n".join(f"  - {w}" for w in weaknesses)

    orig_chars = len(current_prompt)
    min_chars = int(orig_chars * 0.80)
    max_chars = int(orig_chars * 1.20)

    message = f"""## Current Prompt to Improve

{current_prompt}

## Character Count Constraint (CRITICAL)

Original: {orig_chars} chars. Your output MUST be {min_chars}-{max_chars} chars.
Under {min_chars} = REJECTED. Over {max_chars} = REJECTED. Stay within this range.

## Improvement Priorities (MUST address all)

{priorities_text}

## Identified Weaknesses (MUST fix)

{weaknesses_text}
"""

    if failure_history_summary:
        message += f"""
## Failure Blacklist (DO NOT repeat these mistakes)

{failure_history_summary}
"""

    message += f"""
## Instructions

1. Improve the prompt addressing ALL priorities and weaknesses above
2. Output the COMPLETE prompt (not a diff)
3. Keep exactly 7 Korean section headers with emoji
4. Stay within 60 lines
5. Output must be {min_chars}-{max_chars} chars (80-120% of original {orig_chars} chars)
6. Preserve Korean market context and prohibited list
"""

    return message
