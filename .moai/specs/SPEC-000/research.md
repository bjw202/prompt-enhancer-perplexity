# Consolidated Research: Stock Analysis Prompt Enhancer

**Date**: 2026-02-28
**Team**: moai-plan-prompt-enhancer (researcher + analyst + architect)
**Status**: Complete

---

## 1. Project Summary

A Python CLI tool ("prompt-enhancer") that automatically improves a Korean stock swing-trading analysis prompt (~180 lines) using a multi-agent LangGraph pipeline. The system iteratively evaluates, optimizes, and validates prompt quality using 3 LLM providers (Perplexity, Anthropic, OpenAI).

**Input**: Stock name (e.g., "대한조선")
**Process**: Analyst generates analysis → Investor evaluates (7 dimensions) → Optimizer improves prompt → Guardian validates → A/B Judge compares → Human checkpoint → Loop
**Output**: Improved prompt version with higher quality score

---

## 2. API Research (Validated)

### Perplexity sonar-pro
- Pricing: $3/1M input + $15/1M output + $6-14/1K requests
- Rate limit: 50 RPM (Tier 0)
- Package: `langchain-perplexity` (sonar-pro is default model)
- Feature: `search_recency_filter="week"` for 72-hour data
- RISK: Citation bugs (GitHub #29568, #30439) — fallback extraction needed
- RISK: Structured output only for Tier 3+ — do NOT rely on it

### langchain-anthropic
- CRITICAL: Must be `>=1.1.0` (NOT >=0.3 as in original plan)
- `with_structured_output(method="json_schema")` for Investor/Optimizer/Guardian
- Model: `claude-sonnet-4-20250514` (confirmed)

### LangGraph
- `langgraph-checkpoint-sqlite` is separate PyPI package (explicit dependency needed)
- `interrupt()` for human-in-the-loop validated
- `thread_id` required in config for state persistence

### langchain-openai
- Standard GPT-4o integration, no issues

---

## 3. Architecture Design

### State Machine Workflow
```
initialize → analyst → investor → check_score
                                       │
                           score≥85 → finalize → END
                           score<85 → optimizer → guardian
                                                  /    \
                                            APPROVE  REJECT → record_failure → retry
                                               │
                                          ab_execute → ab_compare
                                                      /        \
                                                 new_wins   current_wins → record_failure
                                                    │
                                            human_checkpoint (interrupt)
                                                /        \
                                           Approve    Reject → record_failure
                                               │
                                          promote_new → check_iteration → (loop)
```

### Key Design Decisions
1. **Guardian**: Two-layer (hard-coded Python checks first, then LLM semantic drift)
2. **A/B Judge**: Double-run with swapped positions (bias elimination)
3. **Storage**: Raw SQL with typed helper functions (no ORM)
4. **Config**: pydantic-settings (env-based)
5. **Error handling**: Return partial state, never raise (LangGraph integrity)

### Anti-Degradation Mechanisms
1. A/B Testing: New must beat old by +2 points in BOTH position runs
2. Negative Constraints: 250 lines max, 7 sections preserved, 80-120% length
3. Failure Reflection: Last 5 failures injected into Optimizer context
4. Guardian Veto: 6 invariant conditions (hard-coded) + semantic drift (LLM)
5. Loop Termination: Max iterations, consecutive failure limit, target score

---

## 4. SPEC Decomposition (7 SPECs)

| SPEC | Title | Phase | Dependencies | Key Deliverables |
|------|-------|-------|-------------|-----------------|
| SPEC-001 | Foundation & State | Phase 1 | None | pyproject.toml, state.py, config.py, .env.example |
| SPEC-002 | Storage Layer | Phase 1 | SPEC-001 | SQLite schema, prompt/evaluation/failure stores |
| SPEC-003 | Analyst Node | Phase 2 | SPEC-001, SPEC-002 | Perplexity integration, rate limiter |
| SPEC-004 | Investor & Evaluator | Phase 2 | SPEC-001, SPEC-002 | 7-dimension scoring, rubric, metrics |
| SPEC-005 | Optimizer & Guardian | Phase 2 | SPEC-001, SPEC-002 | Prompt improvement, intent validation |
| SPEC-006 | A/B Judge & Graph Assembly | Phase 3 | SPEC-003, SPEC-004, SPEC-005 | LangGraph workflow, conditional routing, human review |
| SPEC-007 | CLI & Integration | Phase 4 | SPEC-006 | Typer CLI (5 commands), Rich UI, E2E tests |

### Dependency Graph
```
SPEC-001 (Foundation)
    │
    └──► SPEC-002 (Storage)
              │
              ├──► SPEC-003 (Analyst)     ─┐
              ├──► SPEC-004 (Investor)     ├──► SPEC-006 (Graph Assembly)
              └──► SPEC-005 (Opt+Guardian) ─┘         │
                                                       └──► SPEC-007 (CLI)
```

SPEC-003, SPEC-004, SPEC-005 can be developed in parallel after SPEC-002.

---

## 5. Technology Stack (Corrected)

### Core Dependencies
```
langgraph>=0.4
langgraph-checkpoint-sqlite>=2.0   # SEPARATE package (researcher finding)
langchain-core>=0.3
langchain-anthropic>=1.1.0          # CORRECTED from >=0.3
langchain-openai>=0.3
langchain-perplexity>=0.1
pydantic>=2.0
pydantic-settings>=2.0
typer>=0.12
rich>=13.0
python-dotenv>=1.0
```

### Dev Dependencies
```
pytest>=8.0
pytest-asyncio>=0.24
pytest-mock>=3.0
ruff>=0.8
mypy>=1.13
coverage>=7.0
```

---

## 6. Risk Register

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| langchain-anthropic version mismatch | High | High | Pin >=1.1.0, test structured output early |
| Perplexity citation bugs | Medium | Medium | Fallback extraction from additional_kwargs |
| LangGraph API instability | Medium | High | Pin exact version, isolate to graph.py |
| Structured output parse failures | Medium | Medium | Fallback parser + never crash workflow |
| Cost escalation ($3-5/run) | Medium | Low | Cache analyst outputs, --dry-run flag |
| Guardian false positives | Medium | Medium | Configurable strict mode, --bypass-guardian |
| Human interrupt blocking | Low | Medium | 30-min timeout, --auto-approve flag |
| Optimizer ↔ Guardian infinite loop | Medium | High | 3 consecutive rejections → human checkpoint |

---

## 7. Detailed References

- Analyst requirements analysis: `.moai/specs/requirements-analysis.md`
- Architect design document: `.claude/plans/bright-giggling-matsumoto.md`
- Original implementation plan: `docs/implementation-plan.md`
- Gemini multi-agent suggestion: `docs/gemini-suggestion.md`
