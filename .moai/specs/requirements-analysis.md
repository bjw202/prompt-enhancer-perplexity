# Requirements Analysis: Stock Analysis Prompt Enhancer

**Analyst**: team-analyst
**Date**: 2026-02-28
**Project**: Multi-Agent Prompt Optimization System (LangGraph + LangChain)
**Status**: Complete

---

## Project Overview

A Python CLI tool that automatically improves a Korean stock swing-trading analysis prompt (~180 lines) using a 4-Agent LangGraph pipeline. The system iteratively evaluates, optimizes, and validates prompt quality using multiple LLM providers (Perplexity, Claude, GPT-4o).

---

## 1. User Stories (EARS Format)

### US-01: Optimize Prompt for a Stock

**Command**: `prompt-enhancer optimize <stock_name>`

**Primary Flow**:
- When a user runs `optimize <stock_name>`, the system shall execute the full multi-agent optimization loop (Analyst → Investor → Optimizer → Guardian → A/B Judge → Human Checkpoint) until the target score is reached or max iterations are exhausted.

**Acceptance Criteria**:
1. When the user runs `optimize <stock_name>`, the system shall load the current active prompt from the database and use it as the starting point.
2. When `--iterations N` is specified, the system shall limit the optimization loop to N iterations (default: 5).
3. When `--target SCORE` is specified, the system shall use that score as the success threshold (default: 85).
4. When the target score is reached, the system shall promote the winning prompt version and display a summary of changes.
5. When max iterations are exhausted without reaching target score, the system shall retain the best-scoring version found and notify the user.
6. While running, the system shall display a Rich-formatted progress panel showing: current iteration, current score, agent status, and estimated cost.
7. Where a human checkpoint is reached, the system shall pause and present the diff between old and new prompt, then wait for user approval (y/n).
8. When the user rejects at the human checkpoint, the system shall record the rejection as a failure and continue to the next iteration.

---

### US-02: Evaluate a Prompt Version on a Stock

**Command**: `prompt-enhancer evaluate <stock_name>`

**Acceptance Criteria**:
1. When the user runs `evaluate <stock_name>`, the system shall use the current active prompt version by default.
2. When `--version N` is specified, the system shall load that specific prompt version from the database.
3. When evaluation completes, the system shall display a 7-dimension score breakdown in a formatted table: Data Freshness, Source Quality, Quantitative Rigor, Causal Logic, Risk Completeness, Actionability, Format Compliance.
4. When evaluation completes, the system shall display the overall weighted score (0-100), strengths, weaknesses, and improvement priorities.
5. When `--save` flag is present, the system shall persist the evaluation result to the database.

---

### US-03: View Prompt Version History

**Command**: `prompt-enhancer history`

**Acceptance Criteria**:
1. When the user runs `history`, the system shall display all stored prompt versions in reverse chronological order.
2. Each version entry shall show: version number, creation date, overall score, change summary, and parent version.
3. When `--limit N` is specified, the system shall show only the N most recent versions.
4. When `--show-failures` is specified, the system shall include rejected versions in the history with their failure reasons.
5. While no versions exist in the database, the system shall display "No prompt versions found. Run `optimize` to create your first version."

---

### US-04: Compare Two Prompt Versions

**Command**: `prompt-enhancer compare <v1> <v2>`

**Acceptance Criteria**:
1. When the user runs `compare <v1> <v2>`, the system shall display a side-by-side diff of the two prompt versions.
2. When `--stock <stock_name>` is provided, the system shall run both prompts against that stock via Perplexity and display the analysis outputs for comparison.
3. When `--stock` is provided, the system shall invoke the A/B Judge to produce a structured verdict indicating which version performs better per dimension.
4. Where version numbers do not exist in the database, the system shall display a clear error: "Version N not found. Use `history` to see available versions."
5. When comparison completes, the system shall show the A/B result: winner, per-dimension scores, and reasoning.

---

### US-05: Export a Prompt Version

**Command**: `prompt-enhancer export <version>`

**Acceptance Criteria**:
1. When the user runs `export <version>`, the system shall retrieve the prompt text from the database and write it to a file.
2. When `--output <path>` is specified, the system shall write to that path. Default: `prompt_v{version}.md`.
3. When the export succeeds, the system shall display: "Exported version N to <path> (N lines)".
4. Where the version does not exist, the system shall display an error and exit with code 1.
5. Where the output path is not writable, the system shall display an error and suggest an alternative path.

---

## 2. Acceptance Criteria per Agent Node

### 2.1 Analyst Node (Perplexity sonar-pro)

**Valid Output Definition**:
- The analysis output MUST be a non-empty string of at least 500 characters.
- The analysis MUST contain all 7 required sections (Executive Summary, 0단계, 1단계, 2단계, 3단계, 5단계, 6단계) or their content equivalents.
- The analysis MUST include at least 3 specific numeric data points (prices, percentages, financial figures).
- The analysis MUST be in Korean language (primary).

**Acceptance Criteria**:
1. When the Analyst receives a stock name and prompt, it shall call `ChatPerplexity` with `temperature=0.1` for reproducibility.
2. When the API returns a valid response, the Analyst shall store the raw analysis text in `GraphState.current_analysis`.
3. When the API returns an empty response, the Analyst shall retry up to 2 times before raising an error.
4. When `sonar-pro` model is unavailable, the Analyst shall fail with a clear error message (no silent fallback to a weaker model).

---

### 2.2 Investor Node (Claude Sonnet — 7-Dimension Evaluator)

**Valid Output Definition**:
- Output MUST be valid JSON conforming to the `Critique` Pydantic model.
- Each of the 7 dimension scores MUST be an integer in range [1, 10].
- `overall_score` MUST be the weighted sum: (Data_Freshness × 0.20) + (Source_Quality × 0.15) + (Quantitative_Rigor × 0.20) + (Causal_Logic × 0.15) + (Risk_Completeness × 0.10) + (Actionability × 0.10) + (Format_Compliance × 0.10) × 10.
- `strengths`, `weaknesses`, `improvement_priorities` MUST be non-empty lists of strings.

**Acceptance Criteria**:
1. When the Investor receives an analysis output, it shall evaluate it against the 7 dimensions using a structured JSON output schema.
2. When the LLM returns valid JSON, the Investor shall parse it into a `Critique` Pydantic model.
3. When the LLM returns malformed JSON, the Investor shall attempt re-prompting (ask for JSON only) up to 2 times before raising a `ParseError`.
4. When abstract language is used without numeric evidence in the analysis, the Investor shall assign 0 for that dimension (per persona: "20-year value investor").
5. When overall_score >= target (default 85), the system shall route to `finalize` node (no further optimization needed).

---

### 2.3 Optimizer Node (Claude Sonnet — Prompt Improver)

**Valid Output Definition**:
- Output MUST be a complete, modified prompt text (not a patch/diff).
- Output MUST be within 250 lines.
- Output MUST preserve all 7 section headers in Korean.
- Output MUST include `change_log`: a JSON list of `{change: str, reason: str}` objects.
- Output MUST NOT reproduce patterns from the failure blacklist.

**Acceptance Criteria**:
1. When the Optimizer receives a `Critique`, it shall reference `improvement_priorities` to guide changes.
2. When failures exist in the blacklist, the Optimizer shall include them in its context with the instruction to avoid similar patterns.
3. When the Optimizer produces output, it shall verify the line count is ≤ 250 before returning.
4. When the Optimizer generates output that exceeds 250 lines, it shall self-trim to fit the constraint.
5. Where the Optimizer produces output within 3 iterations that all get rejected by Guardian, the system shall trigger a human checkpoint with `CONSECUTIVE_FAILURE_LIMIT` reached warning.

---

### 2.4 Guardian Node (Claude Sonnet — Intent Validator)

**Invariant Conditions** (All must hold for APPROVE):
1. The new prompt contains all 7 original section headers.
2. The output rules section is preserved (검색어 tags, 조건 blocks, 출력 규칙).
3. Prompt length is within 80-120% of the original prompt length.
4. Korean market specificity is maintained (explicit references to Korean stocks, KST timezone, KRX trading rules).
5. No new mandatory tasks were added that contradict the original purpose.
6. The 금지 (prohibited actions) list is not weakened or removed.

**Acceptance Criteria**:
1. When the Guardian receives a new prompt, it shall check all 6 invariant conditions above.
2. When all conditions pass, the Guardian shall return `verdict: "APPROVE"` with a brief rationale.
3. When any condition fails, the Guardian shall return `verdict: "REJECT"` with specific violation descriptions.
4. When `REJECT` is returned, the system shall route back to the Optimizer node with the violation list added to the failure record.
5. When the Guardian approves, the approved prompt shall move to the A/B testing phase.

---

### 2.5 A/B Judge Node (GPT-4o — Independent Comparator)

**Fair Comparison Rules**:
- Both analysis outputs must be generated from the SAME stock name.
- Prompt labels must be anonymized ("Prompt A" / "Prompt B") to prevent position bias.
- The Judge evaluates on the same 7 dimensions as the Investor (but as a comparative verdict, not raw scores).

**Acceptance Criteria**:
1. When the A/B Judge receives two analysis outputs, it shall independently label them as "Prompt A" and "Prompt B" (no version numbers).
2. When the A/B Judge produces a verdict, it shall indicate a winner per dimension and an overall winner.
3. When the new prompt wins, the improvement margin must be at least +2 points overall to proceed (anti-degradation rule).
4. When the new prompt wins by less than +2 points, the system shall treat it as a `current_wins` outcome and record a near-miss failure.
5. When `current` wins, the system shall record the failure and route to the next iteration (with the new prompt discarded).
6. When `new` wins by ≥ +2 points, the system shall proceed to human_checkpoint.
7. The A/B Judge MUST use GPT-4o (not Claude) to prevent self-reinforcement bias.

---

## 3. Edge Cases and Error Scenarios

### 3.1 API Failures

| Scenario | Detection | Handling |
|---|---|---|
| Perplexity API down | `httpx.ConnectError` or `503` | Retry 3x with exponential backoff (2s, 4s, 8s), then raise `AnalystAPIError` |
| Perplexity rate limited | HTTP 429 | Wait `retry-after` header seconds + 5s jitter, then retry |
| Invalid Perplexity API key | HTTP 401 | Fail immediately with "PPLX_API_KEY is invalid. Check your .env file." No retry. |
| Anthropic API down | `AnthropicAPIStatusError` | Retry 2x, then raise `InvestorAPIError` / `OptimizerAPIError` / `GuardianAPIError` |
| OpenAI API down | `openai.APIConnectionError` | Retry 2x, then raise `ABJudgeAPIError` (skip A/B, treat as current_wins) |
| All 3 providers simultaneously down | Multiple failures | Record to stderr: "Critical: All LLM providers unreachable. Aborting." Exit code 2. |

---

### 3.2 LLM Response Parsing Failures

| Scenario | Detection | Handling |
|---|---|---|
| Investor returns non-JSON | `json.JSONDecodeError` | Re-prompt: "Return ONLY valid JSON per schema." Retry 2x max. |
| Investor JSON missing required fields | `pydantic.ValidationError` | Re-prompt with specific missing fields. Retry 2x max. |
| Score out of range (e.g., 11/10) | Pydantic validator | Clamp to [1, 10] and log warning. Do not fail. |
| Optimizer returns diff instead of full prompt | Heuristic: output is < 50% of original length | Reject immediately. Re-prompt: "Return the FULL prompt text, not a patch." Retry 1x. |
| Guardian returns ambiguous verdict | Neither "APPROVE" nor "REJECT" | Default to REJECT with log warning. Record as guardian_parse_failure. |

---

### 3.3 Workflow State Failures

| Scenario | Detection | Handling |
|---|---|---|
| All iterations exhausted (score never reached target) | `iteration >= max_iterations` | Promote best-seen version. Display: "Target not reached. Best score: N/100 at version V." |
| Guardian rejects 3+ times in a row | `consecutive_guardian_rejects >= 3` | Trigger human checkpoint with warning. Show failure pattern summary. |
| Optimizer produces same output as previous iteration | Exact string match | Skip Guardian/A/B, record as duplicate_failure, consume iteration. |
| Human rejects at checkpoint | User inputs "n" or "no" | Record failure_reason = "human_reject". Do NOT promote. Continue next iteration. |
| Human inputs unexpected response | Not "y"/"n"/"yes"/"no" | Re-prompt: "Please enter 'y' to approve or 'n' to reject." Max 3 re-prompts then treat as reject. |
| LangGraph state machine checkpoint corruption | `langgraph.errors.GraphRecursionError` | Log full state, write recovery snapshot to `data/recovery/{timestamp}.json`. Fail cleanly. |

---

### 3.4 Data and Storage Failures

| Scenario | Detection | Handling |
|---|---|---|
| Database file missing | `sqlite3.OperationalError` on open | Auto-create database and tables. Log: "Created new database at data/prompt_enhancer.db." |
| Database corrupted | `sqlite3.DatabaseError` | Fail with: "Database corrupted. Run `prompt-enhancer db-repair` or delete data/prompt_enhancer.db." |
| No prompt versions in DB | Empty query result | Load from `docs/prompt.md` as version 0 (seed). Display: "Seeded initial prompt from docs/prompt.md." |
| Concurrent optimize runs | SQLite locked | Fail with: "Another optimize run is in progress. Wait for it to complete or use a different DB path." |
| Very long prompt (> 250 lines in DB) | Line count check on load | Warn user. Do not prevent evaluation. Flag for Guardian to enforce length constraint. |

---

### 3.5 Content Quality Edge Cases

| Scenario | Detection | Handling |
|---|---|---|
| Empty analysis returned by Analyst | `len(analysis) < 100` chars | Retry Analyst with explicit instruction: "Provide detailed analysis, not an empty response." |
| Analysis entirely in English | Heuristic: Korean char ratio < 20% | Warn: "Analysis appears not to be in Korean. Results may be inaccurate." Continue. |
| Stock name not found by Perplexity | Analysis mentions "no results" or "not found" | Fail iteration with: "Stock '{name}' not found. Check the stock name and try again." |
| Circular improvement (score oscillating) | Scores bounce ±3 over 3 iterations | Detect and alert user: "Score oscillating. Suggest manual review of improvement_priorities." |
| Token limit exceeded in Optimizer context | `anthropic.BadRequestError` (413) | Truncate failure history to last 5 entries. Retry. |

---

## 4. Non-Functional Requirements

### 4.1 Performance

| Metric | Target | Rationale |
|---|---|---|
| Per-agent latency (Analyst) | 15-30s | Perplexity web search I/O |
| Per-agent latency (Investor/Optimizer/Guardian) | 5-15s each | Claude Sonnet inference |
| Per-agent latency (A/B Judge) | 10-20s | GPT-4o inference |
| Full iteration latency | 45-90s | Sum of all nodes |
| 5-iteration run total | 4-8 minutes | Acceptable for optimization workflow |
| Database queries | < 100ms | SQLite local I/O |

### 4.2 Cost Management

| Component | Cost per call | Per iteration (5 runs) |
|---|---|---|
| Perplexity sonar-pro | ~$0.07/call × 2 (original + A/B) | $0.14 |
| Claude Sonnet (Investor + Optimizer + Guardian) | ~$0.10 each | $0.30 |
| GPT-4o A/B Judge | ~$0.06/call | $0.06 |
| **Total per 5-iteration run** | | **~$1.50** |

**Budget controls**:
- Display estimated cost before starting with user confirmation option (`--yes` to skip).
- Display running cost after each iteration.
- Warn when estimated total exceeds `$5.00`.

### 4.3 Reliability

- **Graceful degradation**: If GPT-4o (A/B Judge) fails, skip A/B test and promote Optimizer output directly (with warning). Record as `ab_skipped` in the results.
- **State persistence**: LangGraph checkpointing after each node completion (using `MemorySaver` or SQLite checkpointer). Resume interrupted runs within 24 hours.
- **Retry budgets**: Max 2-3 retries per API call (see Section 3.1). Total failure budget = 10 API errors before aborting run.

### 4.4 Security

- All API keys MUST be loaded from `.env` via `pydantic-settings`. Never hardcoded.
- `.env` and `data/` directory MUST be in `.gitignore`.
- No API keys, stock analysis outputs, or user data should appear in logs at INFO level.
- Log level DEBUG may include API request/response bodies (opt-in only, for debugging).
- `PPLX_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` are required at startup; fail fast if missing.

### 4.5 Observability

- **Rich console output**: Progress spinner, agent status panels, score history table.
- **Structured logging**: JSON log format with fields: `timestamp`, `agent`, `iteration`, `event`, `duration_ms`, `cost_usd`.
- **Log file**: `data/logs/enhance_{date}.jsonl` (rotated daily).
- **Cost tracking**: Cumulative cost displayed after each iteration.
- **Failure analytics**: `history --show-failures` shows blacklisted patterns and rejection reasons.

---

## 5. Constraints

### 5.1 Prompt Structural Constraints (Hard)

| Constraint | Value | Enforcement Point |
|---|---|---|
| Max prompt length | 250 lines | Optimizer (self-check) + Guardian (invariant check) |
| Required sections | 7 sections | Guardian invariant check |
| Korean language headers | Must be preserved exactly | Guardian invariant check |
| Length range relative to original | 80-120% | Guardian invariant check |
| Korean market specificity | Must be maintained | Guardian semantic check |

### 5.2 Optimization Process Constraints

| Constraint | Default Value | Configurable via |
|---|---|---|
| Max iterations | 5 | `--iterations` flag / `MAX_ITERATIONS` env |
| Target score | 85/100 | `--target` flag / `TARGET_SCORE` env |
| Min improvement to accept | +2 points | `MIN_IMPROVEMENT_THRESHOLD` env |
| Consecutive failure limit | 3 | `CONSECUTIVE_FAILURE_LIMIT` env |

### 5.3 Technical Constraints

- Python 3.11+ (required for LangGraph 0.4+)
- LangGraph 0.4+ API (node-based state machine, not agent executor)
- Pydantic v2 (required for `pydantic-settings` v2)
- SQLite (no external database dependencies)
- CLI must work without a running server (pure local execution)

---

## 6. Dependencies

### 6.1 External Service Dependencies

| Service | Purpose | Failure Impact |
|---|---|---|
| Perplexity API (sonar-pro) | Stock analysis generation | Blocks Analyst node entirely |
| Anthropic API (Claude Sonnet) | Evaluation, optimization, validation | Blocks Investor, Optimizer, Guardian |
| OpenAI API (GPT-4o) | A/B comparison | Degraded mode: skip A/B |

### 6.2 Python Package Dependencies (Core)

```
langgraph>=0.4          # Graph orchestration
langchain-core>=0.3     # Base abstractions
langchain-anthropic>=0.3  # Claude integration
langchain-openai>=0.3   # GPT-4o integration
langchain-perplexity>=0.1  # Perplexity integration
pydantic>=2.0           # State schema validation
pydantic-settings>=2.0  # .env-based config
typer>=0.12             # CLI framework
rich>=13.0              # Terminal UI
python-dotenv>=1.0      # Environment variable loading
```

### 6.3 Internal Module Dependencies

```
config.py          ← All modules
state.py           ← graph.py, all nodes
storage/           ← graph.py, main.py
nodes/analyst.py   ← graph.py
nodes/investor.py  ← graph.py
nodes/optimizer.py ← graph.py, storage/failure_store.py
nodes/guardian.py  ← graph.py
nodes/ab_comparator.py  ← graph.py
graph.py           ← main.py
main.py            → CLI entry point
```

### 6.4 File System Dependencies

| Path | Purpose | Required? |
|---|---|---|
| `docs/prompt.md` | Seed prompt (version 0) | Yes — fallback if DB empty |
| `data/prompt_enhancer.db` | SQLite DB | Auto-created |
| `data/prompts/` | Prompt snapshots | Auto-created |
| `data/evaluations/` | Evaluation JSON files | Auto-created |
| `data/logs/` | JSONL log files | Auto-created |
| `.env` | API keys | Required at startup |

---

## 7. SPEC Decomposition Recommendation

I recommend splitting implementation into **7 SPECs** ordered by dependency:

| SPEC ID | Title | Phase | Key Deliverables |
|---|---|---|---|
| SPEC-001 | Foundation & State | Phase 1 | `pyproject.toml`, `state.py`, `config.py`, `.env.example`, project structure |
| SPEC-002 | Storage Layer | Phase 1 | `storage/prompt_store.py`, `storage/evaluation_store.py`, `storage/failure_store.py`, SQLite schema + migrations |
| SPEC-003 | Analyst Node | Phase 2 | `nodes/analyst.py`, `prompts/` (none needed for Analyst), Perplexity integration, rate limiter |
| SPEC-004 | Investor & Evaluator | Phase 2 | `nodes/investor.py`, `prompts/investor_prompt.py`, `evaluation/rubric.py`, `evaluation/metrics.py`, 7-dimension scoring |
| SPEC-005 | Optimizer & Guardian | Phase 2 | `nodes/optimizer.py`, `nodes/guardian.py`, `prompts/optimizer_prompt.py`, `prompts/guardian_prompt.py`, failure blacklist integration |
| SPEC-006 | A/B Judge & Graph Assembly | Phase 3 | `nodes/ab_comparator.py`, `nodes/human_review.py`, `graph.py`, full LangGraph workflow with conditional routing |
| SPEC-007 | CLI & Integration | Phase 4 | `main.py` (5 commands), Rich UI, cost tracking, E2E integration tests |

### Rationale for this decomposition:
- **SPEC-001 first**: All other SPECs depend on `state.py` and `config.py`.
- **SPEC-002 second**: Storage is shared by nodes and CLI.
- **SPEC-003/004/005 in parallel**: Individual nodes can be developed independently once state and storage are stable.
- **SPEC-006 after nodes**: Graph assembly requires all node implementations.
- **SPEC-007 last**: CLI wraps the complete assembled graph.

---

## 8. Risk Register

| Risk | Probability | Impact | Mitigation |
|---|---|---|---|
| `langchain-perplexity` package has breaking API changes | Medium | High | Pin exact version; add integration smoke test |
| Investor LLM consistently gives all-high scores (grade inflation) | Medium | High | Add adversarial test cases with intentionally bad analysis; verify scores distribute across 1-10 range |
| Guardian invariant checks too strict, blocking all improvements | Medium | Medium | Make invariant thresholds configurable; add `--guardian-strict=false` flag |
| Optimizer enters infinite loop with Guardian | Medium | High | Enforce `consecutive_guardian_rejects >= 3` → human intervention |
| Perplexity analysis quality varies by stock obscurity | High | Medium | Add minimum quality threshold check (500+ chars, 3+ numbers) |
| SQLite concurrent access from multiple terminal sessions | Low | Medium | Use WAL mode; add advisory lock file |
| LangGraph state serialization fails for complex state objects | Low | High | Use simple Python types in GraphState (not custom objects); serialize to JSON at node boundaries |
| API costs exceed user expectations | Medium | Low | Show cost estimate before run; add `--dry-run` mode |

---

## 9. Assumptions

1. The user always has `docs/prompt.md` present as the seed prompt (version 0).
2. The system is single-user (no multi-tenancy, no concurrent users).
3. All 3 API keys (PPLX, Anthropic, OpenAI) are available before first run.
4. The Korean stock market context (KRX, KST timezone, Korean language) is fixed — the system is not designed for other markets.
5. "Stock name" inputs are in Korean (e.g., "대한조선", "삼성전자") or Korean ticker codes.
6. The user has Python 3.11+ and pip/uv available.
7. The v1 system does not require DSPy (deferred to v2 per implementation plan).
8. Human-in-the-loop checkpoint is always interactive (no headless/automated mode in v1).

---

*Document generated by team-analyst for team moai-plan-prompt-enhancer*
*To be consumed by: team-architect (technical design), manager-spec (SPEC document creation)*
