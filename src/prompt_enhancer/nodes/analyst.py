"""Analyst node for the Stock Analysis Prompt Enhancer LangGraph workflow.

The analyst node calls the Perplexity ``sonar-pro`` model to generate a
stock analysis report.  It implements:

* Prompt injection (stock name substitution)
* Retry logic with exponential back-off on HTTP 5xx errors
* Fail-fast on HTTP 401 (authentication error)
* Rate-limit wait on HTTP 429 (with Retry-After parsing)
* Output quality validation (min length, Korean content ratio)
* Citation extraction from ``additional_kwargs["search_results"]``
* Cost tracking (~$3/1M input + ~$15/1M output tokens)
"""

from __future__ import annotations

import asyncio
import logging
import re
import unicodedata
from typing import Any

from langchain_perplexity import ChatPerplexity

from prompt_enhancer.state import GraphState
from prompt_enhancer.utils.prompt_loader import inject_stock_name

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_MODEL = "sonar-pro"
_TEMPERATURE = 0.1

# Cost per 1 million tokens in USD (approximate, sonar-pro pricing)
_COST_PER_1M_INPUT_USD = 3.0
_COST_PER_1M_OUTPUT_USD = 15.0

# Quality thresholds
_MIN_RESPONSE_LENGTH = 500
_MIN_KOREAN_RATIO = 0.20  # At least 20% of characters should be Korean

# Retry configuration
_MAX_HTTP_RETRIES = 3  # For 5xx and 429 errors
_BACKOFF_BASE = 2.0    # Exponential back-off: 2s, 4s, 8s
_DEFAULT_RATE_LIMIT_WAIT = 60.0  # Default wait when Retry-After header unavailable
_RATE_LIMIT_JITTER = 5.0  # Additional jitter seconds after 429 wait

# Quality re-prompt retries (empty/short/non-Korean responses)
_MAX_QUALITY_RETRIES = 2


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------


def _is_auth_error(exc: Exception) -> bool:
    """Return True when the exception represents an HTTP 401 error."""
    msg = str(exc).lower()
    return "401" in msg or "unauthorized" in msg


def _is_rate_limit_error(exc: Exception) -> bool:
    """Return True when the exception represents an HTTP 429 error."""
    return "429" in str(exc) or "rate limit" in str(exc).lower()


def _is_server_error(exc: Exception) -> bool:
    """Return True when the exception represents an HTTP 5xx error."""
    msg = str(exc)
    return bool(re.search(r"\b5\d{2}\b", msg))


def _parse_retry_after(exc: Exception) -> float:
    """Parse Retry-After seconds from an exception message.

    Returns:
        Number of seconds to wait, or *_DEFAULT_RATE_LIMIT_WAIT* if unparseable.
    """
    match = re.search(r"[Rr]etry-[Aa]fter:\s*(\d+)", str(exc))
    if match:
        return float(match.group(1))
    return _DEFAULT_RATE_LIMIT_WAIT


def _korean_char_ratio(text: str) -> float:
    """Calculate the fraction of characters that are Korean (Hangul).

    Args:
        text: Input string to analyse.

    Returns:
        Float in [0.0, 1.0].  Returns 0.0 for empty strings.
    """
    if not text:
        return 0.0
    korean_count = sum(
        1 for ch in text if unicodedata.category(ch) == "Lo" and "\uAC00" <= ch <= "\uD7A3"
    )
    return korean_count / len(text)


def _is_quality_response(text: str) -> bool:
    """Return True when *text* passes both length and Korean content checks."""
    if len(text) < _MIN_RESPONSE_LENGTH:
        return False
    return _korean_char_ratio(text) >= _MIN_KOREAN_RATIO


def _extract_citations(additional_kwargs: dict[str, Any]) -> str:
    """Extract citation URLs from Perplexity search_results metadata.

    Args:
        additional_kwargs: The ``additional_kwargs`` dict from the LLM response.

    Returns:
        A formatted string of citation URLs, or empty string if none found.
    """
    search_results: list[dict[str, Any]] = additional_kwargs.get("search_results", [])
    if not search_results:
        return ""
    lines = ["\n\n---\n**References (Citations):**"]
    for i, result in enumerate(search_results, start=1):
        url = result.get("url", "")
        title = result.get("title", url)
        if url:
            lines.append(f"{i}. [{title}]({url})")
    return "\n".join(lines)


def _calculate_cost(usage_metadata: Any) -> float:
    """Estimate cost in USD from usage metadata.

    Args:
        usage_metadata: Usage dict with ``prompt_tokens`` and ``completion_tokens``.

    Returns:
        Estimated cost in USD.
    """
    if usage_metadata is None:
        return 0.0
    try:
        input_tokens: int = usage_metadata.get("prompt_tokens", 0)
        output_tokens: int = usage_metadata.get("completion_tokens", 0)
    except (AttributeError, TypeError):
        return 0.0
    else:
        cost = (input_tokens / 1_000_000) * _COST_PER_1M_INPUT_USD
        cost += (output_tokens / 1_000_000) * _COST_PER_1M_OUTPUT_USD
        return cost


def _build_messages(prompt: str) -> list[dict[str, str]]:
    """Construct the messages list for the LLM invocation."""
    return [{"role": "user", "content": prompt}]


# ---------------------------------------------------------------------------
# Main node
# ---------------------------------------------------------------------------


async def analyst_node(state: GraphState) -> GraphState:
    """Run the Analyst node: call Perplexity sonar-pro and return updated state.

    This node:

    1. Injects the stock name into the current prompt template.
    2. Calls ``ChatPerplexity`` with up to *_MAX_HTTP_RETRIES* retries for
       5xx errors (exponential back-off) and special handling for 429/401.
    3. Validates the response for minimum length and Korean content ratio,
       retrying up to *_MAX_QUALITY_RETRIES* additional times.
    4. Extracts citations from ``additional_kwargs["search_results"]``.
    5. Tracks token-based API cost and accumulates it in ``total_cost_usd``.

    This function **never raises** - on unrecoverable errors it returns the
    state with ``current_analysis`` set to an error description.

    Args:
        state: The current LangGraph :class:`GraphState`.

    Returns:
        Updated :class:`GraphState` with ``current_analysis`` and
        ``total_cost_usd`` populated.
    """
    # Inject stock name into prompt template
    prompt = inject_stock_name(state.current_prompt, state.stock_name)
    messages = _build_messages(prompt)

    llm = ChatPerplexity(
        model=_MODEL,
        temperature=_TEMPERATURE,
    )

    # --- HTTP retry loop (5xx / 429 errors) ---
    last_response: Any = None
    last_error: Exception | None = None

    for attempt in range(1, _MAX_HTTP_RETRIES + 1):
        try:
            response = await llm.ainvoke(messages)
            last_response = response
            last_error = None
            break  # Success - exit HTTP retry loop
        except Exception as exc:
            last_error = exc

            if _is_auth_error(exc):
                # Fail immediately - retrying will not help with 401
                logger.exception("Authentication error (401)")
                error_msg = f"[ERROR] Authentication failed: {exc}"
                return state.model_copy(update={"current_analysis": error_msg})

            if _is_rate_limit_error(exc):
                wait_sec = _parse_retry_after(exc) + _RATE_LIMIT_JITTER
                logger.warning(
                    "Rate limit (429): waiting %.1fs before retry. Error: %s",
                    wait_sec,
                    exc,
                )
                await asyncio.sleep(wait_sec)
                continue

            if _is_server_error(exc):
                backoff = _BACKOFF_BASE ** attempt
                logger.warning(
                    "Server error (attempt %d/%d): sleeping %.1fs. Error: %s",
                    attempt, _MAX_HTTP_RETRIES, backoff, exc,
                )
                await asyncio.sleep(backoff)
                continue

            # Unknown error - stop retrying
            logger.exception("Unexpected error from LLM")
            break

    # If all retries exhausted with no successful response
    if last_response is None:
        error_msg = f"[ERROR] LLM call failed after {_MAX_HTTP_RETRIES} retries: {last_error}"
        logger.error(error_msg)
        return state.model_copy(update={"current_analysis": error_msg})

    # --- Quality validation loop (short / non-Korean responses) ---
    content: str = str(last_response.content or "")
    quality_attempt = 0

    while not _is_quality_response(content) and quality_attempt < _MAX_QUALITY_RETRIES:
        quality_attempt += 1
        logger.warning(
            "Quality check failed (attempt %d/%d): len=%d, korean_ratio=%.2f. Re-prompting.",
            quality_attempt, _MAX_QUALITY_RETRIES,
            len(content), _korean_char_ratio(content),
        )
        try:
            response = await llm.ainvoke(messages)
            last_response = response
            content = str(response.content or "")
        except Exception:
            logger.exception("Error during quality re-prompt")
            break  # Use whatever we have

    # --- Extract citations ---
    additional_kwargs: dict[str, Any] = getattr(last_response, "additional_kwargs", {}) or {}
    citations = _extract_citations(additional_kwargs)
    full_analysis = content + citations

    # --- Cost tracking ---
    usage_metadata: Any = getattr(last_response, "usage_metadata", None)
    added_cost = _calculate_cost(usage_metadata)
    new_total_cost = state.total_cost_usd + added_cost

    logger.info(
        "Analyst node complete: len=%d, cost_added=$%.4f, total_cost=$%.4f",
        len(full_analysis), added_cost, new_total_cost,
    )

    return state.model_copy(
        update={
            "current_analysis": full_analysis,
            "total_cost_usd": new_total_cost,
        }
    )
