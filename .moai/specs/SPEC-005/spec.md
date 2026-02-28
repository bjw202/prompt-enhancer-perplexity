# SPEC-005: Optimizer & Guardian

| Field | Value |
|-------|-------|
| SPEC ID | SPEC-005 |
| Title | Optimizer & Guardian |
| Status | Draft |
| Date | 2026-02-28 |
| Author | manager-spec |
| Dependencies | SPEC-001 (state models, config), SPEC-002 (storage — failure history) |
| Phase | Phase 2 |

---

## Overview

Two-node system for prompt improvement and intent validation. The Optimizer improves the prompt based on Investor critique and failure history. The Guardian validates that improvements preserve the original prompt's intent through a two-layer check: hard-coded Python invariant checks (free) followed by LLM-based semantic drift detection (paid, only if Layer 1 passes).

---

## Requirements (EARS Format)

### R-005-01: Optimizer Node

**When** the Optimizer node receives a `GraphState` with `current_critique`, the system **shall**:
1. Reference `improvement_priorities` from the `Critique` to guide changes
2. Inject `failure_history` (last 5 failures) into context with instruction to avoid similar patterns
3. Output the FULL modified prompt text (not a diff/patch)
4. Enforce a maximum of 250 lines on the output
5. Include a `change_log`: list of `{change: str, reason: str}` objects documenting each modification

### R-005-02: Optimizer System Prompt

The system **shall** define an optimizer system prompt that:
- Instructs the LLM to output the complete prompt (not diffs)
- References the Critique's `improvement_priorities` and `weaknesses`
- Includes the failure blacklist with instruction: "Do NOT reproduce these failed patterns"
- Enforces structural constraints: 7 sections, Korean headers, 250 lines max
- Requires a `change_log` documenting each change with reasoning

### R-005-03: Optimizer Output Validation

**When** the Optimizer produces output exceeding 250 lines, the system **shall** self-trim to fit the constraint.

**When** the Optimizer produces output that is less than 50% of the original prompt length, the system **shall** reject it immediately and re-prompt: "Return the FULL prompt text, not a patch." Maximum 1 retry.

### R-005-04: Optimizer Structured Output

**When** calling Claude for optimization, the system **shall** use `with_structured_output` with a response model containing:
- `optimized_prompt: str` — the full prompt text
- `change_log: list[dict]` — list of `{change, reason}` entries

**When** structured output parsing fails, the system **shall** attempt fallback extraction and re-prompt up to 2 times.

### R-005-05: Guardian Layer 1 — Python Invariant Checks

**When** the Guardian receives a new prompt, the system **shall** run 6 hard-coded invariant checks (free, no LLM call):

1. **Section count**: New prompt contains all 7 required section headers
2. **Output rules preserved**: `출력 규칙` section content is preserved (검색어 tags, 조건 blocks)
3. **Length range**: New prompt length is within 80-120% of original prompt length (character count)
4. **Korean market keywords**: Contains at least 2 of: 한국, KOSPI, KST, KRX, 한국어
5. **Korean section headers**: All section headers use Korean format (## + emoji pattern)
6. **Prohibited list preserved**: `금지` list is not weakened or removed

**When** any Layer 1 check fails, the system **shall** return `verdict: "REJECT"` immediately with specific violation descriptions. Layer 2 is NOT invoked.

### R-005-06: Guardian Layer 2 — LLM Semantic Drift Detection

**When** all Layer 1 checks pass, the system **shall** invoke Claude Sonnet for semantic analysis:
- Compare original prompt vs. modified prompt
- Detect semantic drift: changes that alter the fundamental purpose or approach
- Detect new mandatory tasks that contradict the original purpose
- Return `verdict: "APPROVE"` or `verdict: "REJECT"` with rationale

### R-005-07: Guardian System Prompt

The system **shall** define a guardian system prompt that:
- Instructs comparison between original and modified prompts
- Focuses on intent preservation, not cosmetic changes
- Evaluates semantic drift on a scale and rejects if above threshold
- Provides specific violation descriptions when rejecting

### R-005-08: Consecutive Rejection Handling

**When** the Guardian rejects 3 consecutive times, the system **shall**:
1. Increment `GraphState.consecutive_guardian_rejects`
2. Trigger a human checkpoint with `CONSECUTIVE_FAILURE_LIMIT` reached warning
3. Display a summary of the 3 rejection patterns

**When** the Guardian approves, the system **shall** reset `consecutive_guardian_rejects` to 0.

### R-005-09: Failure Recording

**When** the Guardian rejects a prompt, the system **shall** create a `FailureRecord` with:
- `failure_reason: "guardian_reject"`
- `change_description`: summary of what the Optimizer changed
- `details`: the specific violations from the Guardian verdict

### R-005-10: Cost Tracking

**When** Guardian Layer 2 (LLM) is invoked, the system **shall** estimate the API cost and add it to `GraphState.total_cost_usd`. Layer 1 (Python) has zero cost.

---

## Acceptance Criteria

1. Optimizer produces a full prompt (not diff) given a Critique
2. Optimizer output respects 250-line maximum
3. Optimizer includes change_log with at least one entry
4. Optimizer injects failure history into context (verified in prompt construction)
5. Short output (<50% of original) triggers re-prompt
6. Guardian Layer 1 correctly identifies: missing sections, length violations, missing Korean keywords
7. Guardian Layer 1 passes a valid prompt modification
8. Guardian Layer 2 is NOT called when Layer 1 rejects
9. Guardian Layer 2 detects semantic drift in a modified prompt (mocked)
10. Guardian returns APPROVE with empty violations for valid prompts
11. Guardian returns REJECT with specific violations for invalid prompts
12. 3 consecutive rejections triggers human checkpoint flag
13. Successful Guardian approval resets consecutive rejection counter
14. Failure records are created on Guardian rejection
15. Cost tracking only includes Layer 2 (LLM) calls, not Layer 1 (Python)

---

## File List

| File | Purpose |
|------|---------|
| `src/prompt_enhancer/nodes/optimizer.py` | Optimizer node implementation |
| `src/prompt_enhancer/nodes/guardian.py` | Guardian node (Layer 1 + Layer 2) |
| `src/prompt_enhancer/prompts/optimizer_prompt.py` | Optimizer system prompt template |
| `src/prompt_enhancer/prompts/guardian_prompt.py` | Guardian Layer 2 system prompt template |
| `tests/test_nodes/test_optimizer.py` | Optimizer node tests |
| `tests/test_nodes/test_guardian.py` | Guardian node tests (Layer 1 + Layer 2) |

---

## Data Models

### Optimizer Node Signature

```python
async def optimizer_node(state: GraphState) -> GraphState:
    """Improve prompt based on critique and failure history."""
```

### Optimizer Response Model

```python
class OptimizerResponse(BaseModel):
    optimized_prompt: str
    change_log: list[dict]  # [{change: str, reason: str}]
```

### Guardian Node Signature

```python
async def guardian_node(state: GraphState) -> GraphState:
    """Two-layer validation: Python invariants + LLM semantic drift."""
```

### Layer 1 Check Functions

```python
def check_section_count(original: str, modified: str) -> tuple[bool, str]:
    """Check all 7 sections are present."""

def check_output_rules(original: str, modified: str) -> tuple[bool, str]:
    """Check output rules section is preserved."""

def check_length_range(original: str, modified: str) -> tuple[bool, str]:
    """Check 80-120% length range."""

def check_korean_keywords(modified: str) -> tuple[bool, str]:
    """Check Korean market keyword presence."""

def check_korean_headers(modified: str) -> tuple[bool, str]:
    """Check Korean section header format."""

def check_prohibited_list(original: str, modified: str) -> tuple[bool, str]:
    """Check prohibited (금지) list preservation."""
```

---

## Test Plan (TDD: Red-Green-Refactor)

### RED Phase — Write Failing Tests First

**Optimizer Tests:**
1. **test_optimizer_produces_full_prompt**: Mock Claude, verify full prompt output
2. **test_optimizer_respects_line_limit**: Verify 250-line enforcement
3. **test_optimizer_includes_change_log**: Verify change_log is non-empty
4. **test_optimizer_injects_failure_history**: Verify failure history appears in prompt
5. **test_optimizer_rejects_short_output**: Verify <50% length triggers re-prompt
6. **test_optimizer_structured_output_fallback**: Verify fallback on malformed JSON
7. **test_optimizer_references_improvement_priorities**: Verify priorities in prompt construction

**Guardian Layer 1 Tests:**
8. **test_guardian_l1_section_count_pass**: Valid prompt with 7 sections → pass
9. **test_guardian_l1_section_count_fail**: Prompt missing section → fail
10. **test_guardian_l1_length_range_pass**: Prompt within 80-120% → pass
11. **test_guardian_l1_length_too_short**: Prompt < 80% → fail
12. **test_guardian_l1_length_too_long**: Prompt > 120% → fail
13. **test_guardian_l1_korean_keywords_pass**: Contains Korean market terms → pass
14. **test_guardian_l1_korean_keywords_fail**: Missing Korean terms → fail
15. **test_guardian_l1_korean_headers_pass**: Headers in Korean format → pass
16. **test_guardian_l1_prohibited_list_preserved**: 금지 list intact → pass
17. **test_guardian_l1_prohibited_list_removed**: 금지 list missing → fail

**Guardian Layer 2 Tests:**
18. **test_guardian_l2_not_called_on_l1_reject**: Verify Layer 2 skipped
19. **test_guardian_l2_approve_no_drift**: Mocked semantic check → approve
20. **test_guardian_l2_reject_semantic_drift**: Mocked drift detection → reject

**Integration Tests:**
21. **test_guardian_consecutive_rejections**: 3 rejects → human checkpoint flag
22. **test_guardian_approval_resets_counter**: Approve → counter reset to 0
23. **test_guardian_failure_record_creation**: Reject → FailureRecord created

### GREEN Phase — Implement Nodes

Implement optimizer.py, guardian.py, prompt templates.

### REFACTOR Phase

Extract Layer 1 checks into testable pure functions, improve error messages.

---

## Risks

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Optimizer produces diff instead of full prompt | Medium | Medium | Length check (<50% → reject) + explicit instructions |
| Guardian Layer 1 too strict, blocking all improvements | Medium | Medium | Configurable thresholds, `--bypass-guardian` flag (future) |
| Optimizer-Guardian infinite loop | Medium | High | 3 consecutive rejections → human checkpoint |
| Guardian Layer 2 false positives (semantic drift) | Medium | Medium | Tune prompt, provide reference examples |
| Optimizer ignoring failure blacklist | Low | Medium | Test that failure history is included in prompt |

---

## Out of Scope

- Configurable Guardian strictness levels (future enhancement)
- `--bypass-guardian` CLI flag (future, not in v1)
- Multiple optimization strategies (currently single-pass)
- Optimizer prompt caching across iterations
- Guardian approval audit trail (beyond FailureRecord)
