# SPEC-004: Investor & Evaluator

| Field | Value |
|-------|-------|
| SPEC ID | SPEC-004 |
| Title | Investor & Evaluator |
| Status | Draft |
| Date | 2026-02-28 |
| Author | manager-spec |
| Dependencies | SPEC-001 (state models, config), SPEC-002 (storage) |
| Phase | Phase 2 |

---

## Overview

7-dimension evaluation engine using Claude Sonnet as a "20-year value investor" persona. The Investor node receives analysis output from the Analyst, evaluates it against 7 quality dimensions, produces a structured `Critique` with weighted scoring, and routes based on whether the target score is reached. Includes structured output parsing with fallback JSON recovery.

---

## Requirements (EARS Format)

### R-004-01: Investor System Prompt

The system **shall** define an investor system prompt with:
- Persona: 20-year experienced value investor with quantitative bias
- Explicit instruction: score 0 for dimensions where abstract language is used without numeric evidence
- Output schema: `Critique` model (7 dimension scores, strengths, weaknesses, improvement_priorities)
- Evaluation context: the analysis output and the prompt that generated it

### R-004-02: Investor Node

**When** the Investor node receives a `GraphState` with `current_analysis`, the system **shall**:
1. Call `ChatAnthropic(model="claude-sonnet-4-20250514")` with `with_structured_output(Critique)`
2. Pass the `current_analysis` and `current_prompt` as context
3. Parse the response into a `Critique` Pydantic model
4. Compute `overall_score` using the weighted formula
5. Store the `Critique` in `GraphState.current_critique`
6. Update `GraphState.best_score` and `GraphState.best_prompt` if this score is highest

### R-004-03: Structured Output Parsing

**When** the LLM returns valid JSON conforming to `Critique` schema, the system **shall** parse it into the Pydantic model.

**When** the LLM returns malformed JSON, the system **shall**:
1. Extract JSON from the response text using regex fallback
2. Re-prompt with "Return ONLY valid JSON matching this schema: {schema}"
3. Retry up to 2 times maximum

**When** all parse attempts fail, the system **shall** return a partial `GraphState` with error context (never crash the workflow).

### R-004-04: Score Clamping

**When** any dimension score is outside the valid range [1, 10], the system **shall** clamp it:
- Values > 10 → 10
- Values < 1 → 1
- Log a warning when clamping occurs

### R-004-05: Weighted Score Calculation

The system **shall** compute `overall_score` as:
```
overall_score = (data_freshness * 0.20 + source_quality * 0.15 + quantitative_rigor * 0.20 +
                 causal_logic * 0.15 + risk_completeness * 0.10 + actionability * 0.10 +
                 format_compliance * 0.10) * 10
```

Scale: 0-100 (since each dimension is 1-10, weighted sum is 1-10, multiplied by 10).

### R-004-06: Rubric Definition

The system **shall** define evaluation rubrics in `evaluation/rubric.py`:
- Each dimension has a name, weight, and description of what constitutes scores 1, 5, and 10
- Rubric is used to generate the Investor system prompt dynamically

### R-004-07: Metrics Module

The system **shall** provide `evaluation/metrics.py`:
- `calculate_weighted_score(scores: dict[str, int]) -> float` — applies weights and returns 0-100
- `format_score_breakdown(critique: Critique) -> str` — human-readable score table
- `compare_critiques(old: Critique, new: Critique) -> dict` — per-dimension delta

### R-004-08: Cost Tracking

**When** the Investor completes a call, the system **shall** estimate the API cost and add it to `GraphState.total_cost_usd`:
- Claude Sonnet: ~$3/1M input tokens + ~$15/1M output tokens

---

## Acceptance Criteria

1. Investor node produces a valid `Critique` for a given analysis (mocked Claude response)
2. `overall_score` is correctly computed: all 10s → 100.0, all 5s → 50.0, all 1s → 10.0
3. Score clamping works: input 15 → clamped to 10, input -1 → clamped to 1
4. Malformed JSON response triggers re-prompt (up to 2 retries)
5. Complete parse failure returns partial state (no crash)
6. System prompt includes 20-year investor persona
7. Abstract language instruction is present in system prompt
8. `format_score_breakdown` produces readable table with all 7 dimensions
9. `compare_critiques` correctly computes per-dimension deltas
10. `best_score` and `best_prompt` are updated when new score exceeds current best
11. Cost estimate is added to `GraphState.total_cost_usd`
12. Empty or None `current_analysis` is handled gracefully

---

## File List

| File | Purpose |
|------|---------|
| `src/prompt_enhancer/nodes/investor.py` | Investor node implementation |
| `src/prompt_enhancer/prompts/investor_prompt.py` | Investor system prompt template |
| `src/prompt_enhancer/evaluation/__init__.py` | Evaluation package init |
| `src/prompt_enhancer/evaluation/rubric.py` | 7-dimension rubric definitions |
| `src/prompt_enhancer/evaluation/metrics.py` | Score calculation and comparison |
| `tests/test_nodes/test_investor.py` | Investor node tests |
| `tests/test_evaluation/__init__.py` | Test package init |
| `tests/test_evaluation/test_rubric.py` | Rubric definition tests |
| `tests/test_evaluation/test_metrics.py` | Metrics calculation tests |

---

## Data Models

### Investor Node Signature

```python
async def investor_node(state: GraphState) -> GraphState:
    """Evaluate analysis output with 7-dimension rubric."""
```

### Rubric Entry

```python
@dataclass
class RubricDimension:
    name: str
    weight: float
    description: str
    score_1: str  # What score 1 means
    score_5: str  # What score 5 means
    score_10: str  # What score 10 means
```

---

## Test Plan (TDD: Red-Green-Refactor)

### RED Phase — Write Failing Tests First

1. **test_investor_produces_critique**: Mock Claude, verify `Critique` is populated
2. **test_investor_score_calculation**: Known dimension inputs → verify exact `overall_score`
3. **test_investor_score_clamping**: Out-of-range scores → verify clamping
4. **test_investor_malformed_json_retry**: Mock bad JSON → verify re-prompt
5. **test_investor_complete_parse_failure**: Mock 3 bad responses → verify partial state return
6. **test_investor_updates_best_score**: Verify `best_score` tracking
7. **test_investor_persona_in_prompt**: Verify "20-year" and "value investor" in system prompt
8. **test_investor_abstract_language_penalty**: Verify 0-score instruction in prompt
9. **test_calculate_weighted_score_known_inputs**: Unit test for metrics module
10. **test_format_score_breakdown**: Verify human-readable output
11. **test_compare_critiques**: Verify per-dimension deltas
12. **test_rubric_weights_sum_to_one**: Verify all weights sum to 1.0
13. **test_rubric_all_dimensions_defined**: Verify 7 dimensions present
14. **test_investor_cost_tracking**: Verify cost added to state
15. **test_investor_handles_empty_analysis**: Verify graceful handling of None/empty input

### GREEN Phase — Implement Evaluation

Implement investor.py, rubric.py, metrics.py, investor_prompt.py.

### REFACTOR Phase

Extract JSON parsing utilities, improve prompt template readability.

---

## Risks

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Grade inflation (all-high scores) | Medium | High | Adversarial test cases with intentionally bad analysis |
| `with_structured_output` parse failures | Medium | Medium | Fallback JSON regex extraction + re-prompt |
| System prompt too long consuming context | Low | Low | Keep rubric concise, test token count |
| Anthropic API structured output API changes | Low | High | Pin `langchain-anthropic>=1.1.0`, test structured output early |

---

## Out of Scope

- DSPy-based prompt optimization for Investor (v2 roadmap)
- Multi-model evaluation (consensus from multiple LLMs)
- Custom rubric editing by user
- Evaluation persistence to database (handled by graph.py using SPEC-002)
