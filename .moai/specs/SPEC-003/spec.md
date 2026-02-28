# SPEC-003: Analyst Node

| Field | Value |
|-------|-------|
| SPEC ID | SPEC-003 |
| Title | Analyst Node |
| Status | Draft |
| Date | 2026-02-28 |
| Author | manager-spec |
| Dependencies | SPEC-001 (state models, config), SPEC-002 (storage) |
| Phase | Phase 2 |

---

## Overview

Perplexity sonar-pro integration for stock analysis generation. The Analyst node takes a stock name and prompt template, executes a web-search-augmented analysis via Perplexity API, and returns structured analysis text. Includes rate limiting (50 RPM), retry logic, output validation, and citation fallback extraction.

---

## Requirements (EARS Format)

### R-003-01: Perplexity API Integration

**When** the Analyst node receives a `GraphState` with `stock_name` and `current_prompt`, the system **shall**:
1. Instantiate `ChatPerplexity(model="sonar-pro", temperature=0.1)`
2. Set `search_recency_filter="week"` for 72-hour data freshness
3. Compose a user message by injecting `stock_name` into `current_prompt`
4. Invoke the model and store the result in `GraphState.current_analysis`

### R-003-02: Retry Logic

**When** the Perplexity API call fails with a retryable error (HTTP 5xx, connection error), the system **shall** retry up to 3 times with exponential backoff (2s, 4s, 8s).

**When** the API returns HTTP 429 (rate limited), the system **shall** wait for `retry-after` header seconds plus 5s jitter before retrying.

**When** the API returns HTTP 401 (invalid key), the system **shall** fail immediately with: "PPLX_API_KEY is invalid. Check your .env file." No retry.

**When** all retries are exhausted, the system **shall** return a partial `GraphState` with an error recorded (never raise an exception that breaks LangGraph).

### R-003-03: Rate Limiter

The system **shall** implement a token bucket rate limiter for Perplexity API:
- Capacity: 50 requests per minute (Tier 0 limit)
- Refill rate: ~0.833 tokens/second
- **When** the bucket is empty, the system **shall** wait until a token is available before making the request

### R-003-04: Output Validation

**When** the Analyst receives a response, the system **shall** validate:
1. Response is non-empty and at least 500 characters
2. Response contains Korean content (Korean character ratio > 20%)

**If** validation fails, the system **shall** retry the Analyst call with an explicit instruction: "Provide detailed analysis in Korean, not an empty response." Maximum 2 additional retries.

### R-003-05: Prompt Loader

The system **shall** provide a `prompt_loader.py` utility:
- `load_prompt_from_file(path: str) -> str` — read prompt from file
- `load_prompt_from_db(version: int | None = None) -> str` — read from storage (champion if version is None)
- `inject_stock_name(prompt: str, stock_name: str) -> str` — substitute stock name placeholder

### R-003-06: Citation Extraction

**When** the Perplexity response includes citations in `additional_kwargs["search_results"]`, the system **shall** extract and attach them to the analysis output.

**If** citation data is not available in `additional_kwargs` (known Perplexity bug — GitHub issues #29568, #30439), the system **shall** continue without citations and log a warning.

### R-003-07: Cost Tracking

**When** the Analyst completes a call, the system **shall** estimate the API cost and add it to `GraphState.total_cost_usd`:
- Perplexity sonar-pro: ~$3/1M input tokens + ~$15/1M output tokens

---

## Acceptance Criteria

1. Analyst node produces a valid Korean analysis with >500 characters for a given stock name (mocked)
2. Retry logic attempts 3 times on HTTP 5xx with exponential backoff timing
3. Retry logic fails immediately on HTTP 401 without retrying
4. Rate limiter blocks requests when bucket is empty and allows when tokens available
5. Empty response triggers re-prompt with explicit instruction
6. Non-Korean response (< 20% Korean chars) triggers warning
7. Citation extraction works when `additional_kwargs["search_results"]` is present
8. Citation extraction gracefully handles missing `additional_kwargs` (no crash)
9. Prompt loader reads from file successfully
10. Prompt loader reads champion prompt from DB when no version specified
11. `inject_stock_name` correctly substitutes the stock name in prompt template
12. Cost estimate is added to `GraphState.total_cost_usd`
13. All errors return partial `GraphState` — never raise exceptions

---

## File List

| File | Purpose |
|------|---------|
| `src/prompt_enhancer/nodes/__init__.py` | Nodes package init |
| `src/prompt_enhancer/nodes/analyst.py` | Analyst node implementation |
| `src/prompt_enhancer/utils/__init__.py` | Utils package init |
| `src/prompt_enhancer/utils/prompt_loader.py` | Prompt loading from file/DB |
| `src/prompt_enhancer/utils/rate_limiter.py` | Token bucket rate limiter |
| `tests/test_nodes/__init__.py` | Test package init |
| `tests/test_nodes/test_analyst.py` | Analyst node tests |
| `tests/test_utils/__init__.py` | Test package init |
| `tests/test_utils/test_prompt_loader.py` | Prompt loader tests |
| `tests/test_utils/test_rate_limiter.py` | Rate limiter tests |

---

## Data Models

### Analyst Node Signature

```python
async def analyst_node(state: GraphState) -> GraphState:
    """Execute stock analysis via Perplexity sonar-pro."""
```

### Rate Limiter Interface

```python
class TokenBucketRateLimiter:
    def __init__(self, rate: float, capacity: int):
        ...
    async def acquire(self) -> None:
        """Block until a token is available."""
    def available(self) -> int:
        """Return number of available tokens."""
```

---

## Test Plan (TDD: Red-Green-Refactor)

### RED Phase — Write Failing Tests First

1. **test_analyst_produces_analysis**: Mock `ChatPerplexity`, verify `current_analysis` is populated
2. **test_analyst_retry_on_server_error**: Mock 503 response, verify 3 retries with backoff
3. **test_analyst_fail_fast_on_auth_error**: Mock 401, verify immediate failure
4. **test_analyst_rate_limited_retry**: Mock 429 with `retry-after`, verify wait behavior
5. **test_analyst_empty_response_retry**: Mock empty response, verify re-prompt
6. **test_analyst_min_length_validation**: Mock short response (<500 chars), verify retry
7. **test_analyst_korean_content_check**: Mock English-only response, verify warning
8. **test_analyst_citation_extraction**: Mock response with `additional_kwargs`, verify citation capture
9. **test_analyst_citation_fallback**: Mock response without citations, verify graceful handling
10. **test_analyst_cost_tracking**: Verify `total_cost_usd` is incremented
11. **test_rate_limiter_blocking**: Verify limiter blocks when empty
12. **test_rate_limiter_refill**: Verify tokens refill over time
13. **test_prompt_loader_from_file**: Verify file reading
14. **test_prompt_loader_from_db**: Verify DB reading
15. **test_inject_stock_name**: Verify placeholder substitution

### GREEN Phase — Implement Node

Implement analyst.py, prompt_loader.py, rate_limiter.py.

### REFACTOR Phase

Extract retry decorator, improve error messages.

---

## Risks

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Perplexity citation bugs (#29568, #30439) | High | Medium | Fallback extraction from `additional_kwargs` |
| Perplexity API rate limiting at Tier 0 (50 RPM) | High | Medium | Token bucket rate limiter |
| `sonar-pro` model unavailable or deprecated | Low | High | Fail with clear error, no silent model fallback |
| Perplexity structured output not available at Tier 0 | High | Low | Do not rely on structured output from Perplexity |

---

## Out of Scope

- Multiple LLM model fallback (no fallback to weaker models)
- Caching of Perplexity responses (future optimization)
- Parallel analysis of multiple stocks
- Structured output from Perplexity (Tier 3+ only)
