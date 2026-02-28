# SPEC-001: Foundation & State

| Field | Value |
|-------|-------|
| SPEC ID | SPEC-001 |
| Title | Foundation & State |
| Status | Draft |
| Date | 2026-02-28 |
| Author | manager-spec |
| Dependencies | None |
| Phase | Phase 1 |

---

## Overview

Project scaffolding, Pydantic v2 state models, and environment-based configuration for the Stock Analysis Prompt Enhancer. This SPEC establishes the foundational data structures (`GraphState`, `Critique`, `GuardianVerdict`, `ABResult`, `FailureRecord`, `PromptVersion`) and application settings that all subsequent SPECs depend on.

---

## Requirements (EARS Format)

### R-001-01: Project Setup

The system shall provide a `pyproject.toml` with all required dependencies correctly versioned:
- `langgraph>=0.4`
- `langgraph-checkpoint-sqlite>=2.0` (separate package)
- `langchain-core>=0.3`
- `langchain-anthropic>=1.1.0` (NOT `>=0.3`)
- `langchain-openai>=0.3`
- `langchain-perplexity>=0.1`
- `pydantic>=2.0`
- `pydantic-settings>=2.0`
- `typer>=0.12`
- `rich>=13.0`
- `python-dotenv>=1.0`

Dev dependencies:
- `pytest>=8.0`, `pytest-asyncio>=0.24`, `pytest-mock>=3.0`
- `ruff>=0.8`, `mypy>=1.13`, `coverage>=7.0`

### R-001-02: GraphState Model

The system shall define a `GraphState` Pydantic v2 model containing:
- `stock_name: str` — target stock for analysis
- `current_prompt: str` — active prompt text
- `current_analysis: str` — latest Analyst output
- `current_critique: Critique | None` — latest Investor evaluation
- `optimized_prompt: str | None` — Optimizer output
- `guardian_verdict: GuardianVerdict | None` — Guardian decision
- `ab_result: ABResult | None` — A/B comparison result
- `champion_version: int` — current best version number
- `iteration: int` — current loop iteration (starts at 0)
- `max_iterations: int` — loop limit (default 5)
- `target_score: float` — success threshold (default 85.0)
- `best_score: float` — highest score seen so far
- `best_prompt: str` — prompt text with highest score
- `failure_history: list[FailureRecord]` — recent failures for Optimizer context
- `consecutive_guardian_rejects: int` — Guardian rejection counter
- `total_cost_usd: float` — cumulative API cost
- `messages: list` — LangGraph message history

### R-001-03: Critique Model

The system shall define a `Critique` Pydantic v2 model with 7 dimension scores:
- `data_freshness: int` (weight: 0.20) — range [1, 10]
- `source_quality: int` (weight: 0.15) — range [1, 10]
- `quantitative_rigor: int` (weight: 0.20) — range [1, 10]
- `causal_logic: int` (weight: 0.15) — range [1, 10]
- `risk_completeness: int` (weight: 0.10) — range [1, 10]
- `actionability: int` (weight: 0.10) — range [1, 10]
- `format_compliance: int` (weight: 0.10) — range [1, 10]
- `overall_score: float` — computed weighted sum (0-100 scale)
- `strengths: list[str]` — non-empty
- `weaknesses: list[str]` — non-empty
- `improvement_priorities: list[str]` — non-empty

**When** a `Critique` is created, the system **shall** compute `overall_score` as:
`(data_freshness * 0.20 + source_quality * 0.15 + quantitative_rigor * 0.20 + causal_logic * 0.15 + risk_completeness * 0.10 + actionability * 0.10 + format_compliance * 0.10) * 10`

**When** a dimension score is outside [1, 10], the system **shall** clamp it to the valid range.

### R-001-04: GuardianVerdict Model

The system shall define a `GuardianVerdict` Pydantic v2 model:
- `verdict: Literal["APPROVE", "REJECT"]`
- `violations: list[str]` — empty when APPROVE, non-empty when REJECT
- `rationale: str` — explanation of decision

### R-001-05: ABResult Model

The system shall define an `ABResult` Pydantic v2 model:
- `winner: Literal["current", "new"]`
- `current_score: float` — overall score for current prompt
- `new_score: float` — overall score for new prompt
- `margin: float` — score difference (new - current)
- `dimension_scores: dict[str, dict]` — per-dimension comparison
- `reasoning: str` — judge rationale
- `position_a_was: Literal["current", "new"]` — audit field for bias detection

### R-001-06: FailureRecord Model

The system shall define a `FailureRecord` Pydantic v2 model:
- `change_description: str` — what was changed
- `failure_reason: Literal["guardian_reject", "ab_loss", "human_reject", "near_miss", "duplicate"]`
- `iteration: int` — which iteration
- `details: str | None` — additional context
- `created_at: datetime` — timestamp

### R-001-07: PromptVersion Model

The system shall define a `PromptVersion` Pydantic v2 model:
- `id: int | None` — DB primary key
- `version: int` — version number
- `prompt_text: str` — full prompt content
- `change_log: list[dict] | None` — list of `{change, reason}` entries
- `parent_version: int | None` — parent version reference
- `overall_score: float | None` — evaluation score
- `is_champion: bool` — whether this is the active version
- `char_count: int` — character count of prompt_text
- `created_at: datetime | None`

### R-001-08: Configuration (pydantic-settings)

The system shall define a `Settings` class using `pydantic-settings`:
- **API Keys**: `PPLX_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` (required, `SecretStr`)
- **Workflow params**: `MAX_ITERATIONS` (default 5), `TARGET_SCORE` (default 85), `MIN_IMPROVEMENT_THRESHOLD` (default 2), `CONSECUTIVE_FAILURE_LIMIT` (default 3)
- **Model config**: `ANALYST_MODEL` (default "sonar-pro"), `INVESTOR_MODEL` (default "claude-sonnet-4-20250514"), `OPTIMIZER_MODEL`, `GUARDIAN_MODEL`, `AB_JUDGE_MODEL` (default "gpt-4o")
- **Paths**: `DB_PATH` (default "data/prompt_enhancer.db"), `PROMPT_PATH` (default "docs/prompt.md")

**When** any required API key is missing, the system **shall** fail fast with a clear error message.

### R-001-09: Environment File

The system shall provide `.env.example` with all configurable environment variables documented.

---

## Acceptance Criteria

1. `pyproject.toml` installs successfully with `pip install -e ".[dev]"`
2. All Pydantic models validate correct input and reject invalid input
3. `Critique.overall_score` computes correctly for known dimension inputs:
   - Input: all 10s → score = 100.0
   - Input: all 5s → score = 50.0
   - Input: all 1s → score = 10.0
4. Dimension scores outside [1,10] are clamped (e.g., 15 → 10, -1 → 1)
5. `Settings` loads from `.env` file successfully
6. `Settings` fails fast when required API keys are missing
7. `GraphState` can be serialized to JSON and deserialized (LangGraph compatibility)
8. `PromptVersion.char_count` auto-computes from `prompt_text`
9. `GuardianVerdict` with `verdict="REJECT"` requires non-empty `violations` list
10. All models pass `mypy --strict` type checking

---

## File List

| File | Purpose |
|------|---------|
| `pyproject.toml` | Project metadata, dependencies, tool config |
| `.env.example` | Environment variable template |
| `src/prompt_enhancer/__init__.py` | Package init with version |
| `src/prompt_enhancer/state.py` | GraphState, Critique, GuardianVerdict, ABResult, FailureRecord, PromptVersion |
| `src/prompt_enhancer/config.py` | Settings class (pydantic-settings) |
| `tests/__init__.py` | Test package init |
| `tests/conftest.py` | Shared fixtures |
| `tests/test_state.py` | State model unit tests |
| `tests/test_config.py` | Configuration unit tests |

---

## Data Models

See Requirements R-001-02 through R-001-07 for complete Pydantic model specifications.

### Dimension Weights (Constants)

```python
DIMENSION_WEIGHTS = {
    "data_freshness": 0.20,
    "source_quality": 0.15,
    "quantitative_rigor": 0.20,
    "causal_logic": 0.15,
    "risk_completeness": 0.10,
    "actionability": 0.10,
    "format_compliance": 0.10,
}
```

---

## Test Plan (TDD: Red-Green-Refactor)

### RED Phase — Write Failing Tests First

1. **test_critique_weighted_score**: Verify `overall_score` calculation with known inputs
2. **test_critique_score_clamping**: Verify scores outside [1,10] are clamped
3. **test_critique_requires_nonempty_lists**: Verify `strengths`, `weaknesses`, `improvement_priorities` cannot be empty
4. **test_graph_state_defaults**: Verify default values for `iteration`, `target_score`, etc.
5. **test_graph_state_json_serialization**: Verify round-trip JSON serialization
6. **test_guardian_verdict_reject_requires_violations**: Verify REJECT verdict requires violations
7. **test_ab_result_position_audit**: Verify `position_a_was` field is required
8. **test_failure_record_valid_reasons**: Verify only allowed `failure_reason` values
9. **test_prompt_version_char_count**: Verify `char_count` auto-computation
10. **test_settings_loads_from_env**: Verify config loads from `.env` file
11. **test_settings_fails_on_missing_keys**: Verify fast-fail on missing API keys
12. **test_settings_defaults**: Verify default values for workflow params

### GREEN Phase — Implement Models

Implement the minimum code to pass each test.

### REFACTOR Phase — Clean Up

Extract shared validators, add docstrings where logic is non-obvious.

---

## Risks

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Pydantic v2 model incompatibility with LangGraph state | Medium | High | Test GraphState JSON serialization with LangGraph early |
| `langchain-anthropic>=1.1.0` not available | Low | High | Pin version, test in CI |
| `langgraph-checkpoint-sqlite` not installable | Low | High | Verify package exists on PyPI before finalizing pyproject.toml |

---

## Out of Scope

- SQLite database operations (SPEC-002)
- LLM API integrations (SPEC-003, SPEC-004, SPEC-005)
- LangGraph workflow assembly (SPEC-006)
- CLI interface (SPEC-007)
- Any actual prompt optimization logic
