# SPEC-006: A/B Judge & Graph Assembly

| Field | Value |
|-------|-------|
| SPEC ID | SPEC-006 |
| Title | A/B Judge & Graph Assembly |
| Status | Draft |
| Date | 2026-02-28 |
| Author | manager-spec |
| Dependencies | SPEC-001, SPEC-002, SPEC-003, SPEC-004, SPEC-005 |
| Phase | Phase 3 |

---

## Overview

Three components: (1) A/B Judge using GPT-4o for bias-free prompt comparison with double-run position swapping, (2) LangGraph StateGraph assembly connecting all nodes with conditional routing, and (3) Human-in-the-loop checkpoint with Rich diff display. This SPEC integrates all individual nodes from SPEC-003/004/005 into the complete optimization workflow.

---

## Requirements (EARS Format)

### A/B Judge

#### R-006-01: Double-Run A/B Comparison

**When** the A/B Judge receives the current and new prompts, the system **shall**:
1. Run the Analyst (Perplexity) twice with the same stock: once with current prompt, once with new prompt
2. Execute GPT-4o comparison twice with swapped positions:
   - Run 1: current = "Prompt A", new = "Prompt B"
   - Run 2: current = "Prompt B", new = "Prompt A"
3. Record `position_a_was` audit field for each run
4. **The new prompt must win BOTH position runs to be promoted**

#### R-006-02: Anonymized Labels

**When** presenting prompts to GPT-4o, the system **shall**:
- Use labels "Prompt A" and "Prompt B" only (no version numbers)
- Never reveal which is "current" or "new" to the judge

#### R-006-03: Minimum Improvement Margin

**When** the new prompt wins both runs, the system **shall** require a minimum margin of +2 points overall for promotion.

**When** the margin is less than +2 points, the system **shall** treat it as `current_wins` and record a `near_miss` failure.

#### R-006-04: A/B Judge Degraded Mode

**If** GPT-4o API fails after 2 retries, the system **shall** skip the A/B test and promote the Optimizer output directly, recording `ab_skipped` in the result. A warning shall be displayed.

#### R-006-05: A/B Judge System Prompt

The system **shall** define a judge prompt that:
- Evaluates on the same 7 dimensions as the Investor
- Produces a comparative verdict (not raw scores)
- Indicates per-dimension winner and overall winner
- Uses GPT-4o (NOT Claude) to prevent self-reinforcement bias

#### R-006-06: A/B Cost Tracking

**When** the A/B Judge completes, the system **shall** add the cost of 2 Perplexity calls + 2 GPT-4o calls to `GraphState.total_cost_usd`.

### Graph Assembly

#### R-006-07: LangGraph StateGraph Definition

The system **shall** define a `StateGraph` with the following nodes:
- `initialize` — load champion prompt, set up state
- `analyst_execute` — run Analyst (Perplexity)
- `investor_critique` — run Investor (Claude)
- `check_score` — conditional routing based on score vs target
- `optimizer_improve` — run Optimizer (Claude)
- `guardian_validate` — run Guardian (Python + Claude)
- `ab_execute` — run Analyst for both prompts (A/B preparation)
- `ab_compare` — run A/B Judge (GPT-4o, double-run)
- `human_checkpoint` — human-in-the-loop pause
- `promote_new` — promote winning prompt in DB
- `record_failure` — save failure to DB
- `check_iteration` — loop termination check
- `finalize` — summarize results, end

#### R-006-08: Conditional Routing Functions

The system **shall** implement routing functions:

**route_after_score_check(state)**:
- **When** `overall_score >= target_score` → route to `finalize`
- **When** `overall_score < target_score` → route to `optimizer_improve`

**route_after_guardian(state)**:
- **When** `verdict == "APPROVE"` → route to `ab_execute`
- **When** `verdict == "REJECT"` AND `consecutive_guardian_rejects >= 3` → route to `human_checkpoint`
- **When** `verdict == "REJECT"` AND `consecutive_guardian_rejects < 3` → route to `record_failure` → `check_iteration`

**route_after_ab(state)**:
- **When** new wins both runs with margin >= +2 → route to `human_checkpoint`
- **When** current wins or margin < +2 → route to `record_failure` → `check_iteration`

**route_after_human(state)**:
- **When** user approves → route to `promote_new` → `check_iteration`
- **When** user rejects → route to `record_failure` → `check_iteration`

**check_iteration(state)**:
- **When** `iteration >= max_iterations` → route to `finalize`
- **Otherwise** → increment iteration, route to `optimizer_improve`

#### R-006-09: Checkpointing

The system **shall** use `SqliteSaver` from `langgraph-checkpoint-sqlite` for state persistence:
- Checkpoint after each node completion
- Use `thread_id` per session for state isolation
- Enable resume of interrupted runs within 24 hours

#### R-006-10: Human-in-the-Loop

**When** a human checkpoint is reached, the system **shall**:
1. Use LangGraph `interrupt()` to pause execution
2. Display a Rich-formatted diff between current and new prompt
3. Display the score summary (current vs. new)
4. Wait for user approval (y/n)

**When** the user does not respond within 30 minutes, the system **shall** auto-reject and continue.

**When** `--auto-approve` flag is set, the system **shall** skip human checkpoints and auto-approve.

### Human Review

#### R-006-11: Rich Diff Display

The system **shall** display:
- Side-by-side diff of current vs. new prompt (highlighted changes)
- Score comparison table (7 dimensions + overall)
- Change log from Optimizer
- A/B Judge verdict summary

### Comparison Module

#### R-006-12: Comparison Logic

The system **shall** provide `evaluation/comparison.py`:
- `prepare_ab_inputs(current_prompt, new_prompt, stock_name) -> dict` — prepare Analyst inputs
- `aggregate_double_run(run1_result, run2_result) -> ABResult` — combine two position-swapped results
- `check_promotion_criteria(ab_result: ABResult, min_margin: float = 2.0) -> bool` — verify win conditions

---

## Acceptance Criteria

1. A/B Judge executes double-run with swapped positions
2. `position_a_was` correctly records which prompt was in position A
3. New prompt must win BOTH runs for promotion
4. Margin < +2 points treated as `current_wins` with `near_miss` failure
5. GPT-4o failure → graceful skip with warning (not crash)
6. All routing functions correctly branch based on state conditions
7. `route_after_score_check`: score >= target → finalize, score < target → optimize
8. `route_after_guardian`: APPROVE → A/B, REJECT × 3 → human, REJECT < 3 → record failure
9. `route_after_ab`: new wins → human, current wins → record failure
10. `route_after_human`: approve → promote, reject → record failure
11. `check_iteration`: max reached → finalize, otherwise → continue
12. SqliteSaver checkpointing works (state persisted and resumable)
13. `interrupt()` pauses execution at human checkpoint
14. Human review displays Rich diff and score comparison
15. 30-minute timeout auto-rejects human checkpoint
16. `--auto-approve` skips human checkpoints
17. Full graph integration test passes with all-mocked LLMs

---

## File List

| File | Purpose |
|------|---------|
| `src/prompt_enhancer/nodes/ab_comparator.py` | A/B Judge node (double-run, GPT-4o) |
| `src/prompt_enhancer/nodes/human_review.py` | Human-in-the-loop node |
| `src/prompt_enhancer/prompts/ab_judge_prompt.py` | A/B Judge system prompt template |
| `src/prompt_enhancer/evaluation/comparison.py` | A/B comparison logic (prepare, aggregate, check) |
| `src/prompt_enhancer/graph.py` | LangGraph StateGraph assembly |
| `tests/test_nodes/test_ab_comparator.py` | A/B Judge tests |
| `tests/test_nodes/test_human_review.py` | Human review tests |
| `tests/test_evaluation/test_comparison.py` | Comparison logic tests |
| `tests/test_graph.py` | Graph assembly and routing tests |

---

## Data Models

### A/B Comparator Node Signature

```python
async def ab_execute_node(state: GraphState) -> GraphState:
    """Run Analyst twice for A/B comparison preparation."""

async def ab_compare_node(state: GraphState) -> GraphState:
    """Execute GPT-4o double-run comparison."""
```

### Human Review Node Signature

```python
async def human_review_node(state: GraphState) -> GraphState:
    """Pause for human approval using LangGraph interrupt()."""
```

### Routing Function Signatures

```python
def route_after_score_check(state: GraphState) -> str:
    """Route to 'finalize' or 'optimizer_improve'."""

def route_after_guardian(state: GraphState) -> str:
    """Route to 'ab_execute', 'human_checkpoint', or 'record_failure'."""

def route_after_ab(state: GraphState) -> str:
    """Route to 'human_checkpoint' or 'record_failure'."""

def route_after_human(state: GraphState) -> str:
    """Route to 'promote_new' or 'record_failure'."""

def check_iteration(state: GraphState) -> str:
    """Route to 'finalize' or 'optimizer_improve'."""
```

### Graph Builder

```python
def build_graph(checkpointer=None) -> CompiledGraph:
    """Build and compile the LangGraph optimization workflow."""
```

---

## Test Plan (TDD: Red-Green-Refactor)

### RED Phase — Write Failing Tests First

**A/B Judge Tests:**
1. **test_ab_double_run_both_positions**: Mock GPT-4o, verify two runs with swapped positions
2. **test_ab_position_a_was_recorded**: Verify audit field correctness
3. **test_ab_new_wins_both_runs**: Both runs agree → new wins
4. **test_ab_split_decision**: Runs disagree → current wins (safety)
5. **test_ab_margin_below_threshold**: Margin < 2 → near_miss failure
6. **test_ab_gpt4o_failure_graceful**: Mock API error → skip with warning
7. **test_ab_anonymized_labels**: Verify "Prompt A"/"Prompt B" used, no version numbers
8. **test_ab_cost_tracking**: Verify cost includes 2 Perplexity + 2 GPT-4o calls

**Routing Function Tests:**
9. **test_route_score_above_target**: score >= 85 → finalize
10. **test_route_score_below_target**: score < 85 → optimizer
11. **test_route_guardian_approve**: APPROVE → ab_execute
12. **test_route_guardian_reject_below_limit**: REJECT, count < 3 → record_failure
13. **test_route_guardian_reject_at_limit**: REJECT, count >= 3 → human_checkpoint
14. **test_route_ab_new_wins**: new wins + margin >= 2 → human_checkpoint
15. **test_route_ab_current_wins**: current wins → record_failure
16. **test_route_human_approve**: user approves → promote_new
17. **test_route_human_reject**: user rejects → record_failure
18. **test_check_iteration_max_reached**: iteration >= max → finalize
19. **test_check_iteration_continue**: iteration < max → optimizer

**Graph Integration Tests:**
20. **test_graph_happy_path**: All mocked → score >= target on first eval → finalize
21. **test_graph_optimization_loop**: Score < target → optimize → approve → AB win → human approve → promote
22. **test_graph_guardian_rejection_loop**: Guardian rejects 3x → human checkpoint
23. **test_graph_max_iterations_exit**: Hit max iterations → finalize with best version

**Human Review Tests:**
24. **test_human_review_interrupt**: Verify interrupt() is called
25. **test_human_review_auto_approve**: --auto-approve → skip human
26. **test_human_review_timeout**: 30-min timeout → auto-reject

**Comparison Tests:**
27. **test_prepare_ab_inputs**: Verify correct input preparation
28. **test_aggregate_double_run**: Verify result aggregation
29. **test_check_promotion_criteria**: Verify win condition checking

### GREEN Phase — Implement Graph

Implement ab_comparator.py, human_review.py, comparison.py, graph.py.

### REFACTOR Phase

Extract routing logic, simplify graph builder, improve node error handling.

---

## Risks

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| LangGraph API instability (0.4+) | Medium | High | Pin exact version, isolate to graph.py |
| `interrupt()` not working with SqliteSaver | Low | High | Test early, fallback to input() |
| A/B double-run doubles Perplexity cost | High | Medium | Document cost, --dry-run flag |
| Position bias not eliminated by double-run | Low | Medium | Audit `position_a_was` field in results |
| LangGraph state serialization fails | Low | High | Use simple types in GraphState |
| Human checkpoint blocks indefinitely | Low | Medium | 30-minute timeout + auto-reject |

---

## Out of Scope

- Parallel A/B analysis execution (sequential for simplicity in v1)
- Multi-stock A/B comparison
- Custom routing logic configurable by user
- Graph visualization / debugging UI
- Distributed graph execution
