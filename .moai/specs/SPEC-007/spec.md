# SPEC-007: CLI & Integration

| Field | Value |
|-------|-------|
| SPEC ID | SPEC-007 |
| Title | CLI & Integration |
| Status | Draft |
| Date | 2026-02-28 |
| Author | manager-spec |
| Dependencies | SPEC-001, SPEC-002, SPEC-003, SPEC-004, SPEC-005, SPEC-006 |
| Phase | Phase 4 |

---

## Overview

Typer-based CLI interface with 5 commands (optimize, evaluate, history, compare, export), Rich progress panel, cost tracking, and end-to-end integration testing. This SPEC wraps the entire LangGraph workflow into a user-friendly command-line tool with real-time progress display and cost awareness.

---

## Requirements (EARS Format)

### CLI Commands

#### R-007-01: optimize Command

**When** the user runs `prompt-enhancer optimize <stock_name>`, the system **shall**:
1. Load the champion prompt from the database
2. Initialize the LangGraph workflow with SqliteSaver checkpointing
3. Execute the full optimization loop (Analyst → Investor → Optimizer → Guardian → A/B → Human)
4. Display a Rich progress panel during execution
5. Display the final result summary

**Flags**:
- `--iterations N` (default: 5) — maximum optimization iterations
- `--target SCORE` (default: 85) — target score threshold
- `--auto-approve` — skip human checkpoints
- `--yes` — skip cost confirmation prompt
- `--dry-run` — show estimated cost and exit without running

#### R-007-02: evaluate Command

**When** the user runs `prompt-enhancer evaluate <stock_name>`, the system **shall**:
1. Load the current champion prompt (or specified version)
2. Run the Analyst to generate analysis
3. Run the Investor to evaluate (7-dimension scoring)
4. Display the score breakdown in a Rich table

**Flags**:
- `--version N` — evaluate a specific prompt version (default: champion)

#### R-007-03: history Command

**When** the user runs `prompt-enhancer history`, the system **shall**:
1. Retrieve all prompt versions from the database
2. Display in a Rich table: version, date, score, change summary, champion marker
3. Reverse chronological order

**Flags**:
- `--limit N` — show only N most recent versions
- `--show-failures` — include rejected versions with failure reasons

**While** no versions exist, the system **shall** display: "No prompt versions found. Run `optimize` to create your first version."

#### R-007-04: compare Command

**When** the user runs `prompt-enhancer compare <v1> <v2>`, the system **shall**:
1. Retrieve both prompt versions from the database
2. Display a side-by-side diff

**Flags**:
- `--stock <stock_name>` — run both prompts against the stock and display analysis outputs + A/B verdict

**Where** a version does not exist, the system **shall** display: "Version N not found. Use `history` to see available versions."

#### R-007-05: export Command

**When** the user runs `prompt-enhancer export <version>`, the system **shall**:
1. Retrieve the prompt text from the database
2. Write it to a file

**Flags**:
- `--output <path>` — output file path (default: `prompt_v{version}.md`)

**When** export succeeds, display: "Exported version N to <path> (N lines)"
**Where** version does not exist, display error and exit with code 1.

### Rich UI

#### R-007-06: Progress Panel

**While** the optimize command is running, the system **shall** display a Rich live panel:
- Current iteration (e.g., "Iteration 2/5")
- Current score (e.g., "Score: 72.5 / 85.0")
- Active agent status (e.g., "Agent: Investor — Evaluating analysis...")
- Estimated cost so far (e.g., "Cost: $0.42")
- Progress bar (iterations completed / total)

#### R-007-07: Score Display

**When** evaluation completes, the system **shall** display:
- A Rich table with all 7 dimensions: name, score (1-10), weight, weighted score
- Overall score (0-100) with color coding (green >= 85, yellow >= 70, red < 70)
- Strengths list (bulleted)
- Weaknesses list (bulleted)
- Improvement priorities (numbered)

#### R-007-08: Cost Warning

**When** the estimated total cost exceeds $5.00, the system **shall** display a warning: "Warning: Estimated cost exceeds $5.00. Current: $X.XX"

**When** the optimize command starts (unless `--yes` is set), the system **shall** display estimated cost and prompt for confirmation.

### Diff Utilities

#### R-007-09: Diff Display

The system **shall** provide `utils/diff_utils.py`:
- `show_diff(old_text: str, new_text: str) -> None` — display Rich-formatted unified diff
- `show_side_by_side(old_text: str, new_text: str) -> None` — side-by-side comparison

### Error Handling

#### R-007-10: User-Friendly Errors

**When** required API keys are missing, the system **shall** display: "Error: Missing API key(s). Set PPLX_API_KEY, ANTHROPIC_API_KEY, OPENAI_API_KEY in your .env file."

**When** the database does not exist, the system **shall** auto-initialize it and display: "Created new database at data/prompt_enhancer.db"

**When** an invalid stock name is provided (analysis returns "not found"), the system **shall** display: "Stock '{name}' not found. Check the stock name and try again."

### Integration

#### R-007-11: Package Entry Point

The system **shall** define a console script entry point in `pyproject.toml`:
```
[project.scripts]
prompt-enhancer = "prompt_enhancer.main:app"
```

---

## Acceptance Criteria

1. `prompt-enhancer optimize <stock>` executes the full loop (E2E with mocked LLMs)
2. `prompt-enhancer evaluate <stock>` displays 7-dimension score table
3. `prompt-enhancer history` displays version list in table format
4. `prompt-enhancer history --show-failures` includes rejected versions
5. `prompt-enhancer compare <v1> <v2>` displays diff
6. `prompt-enhancer compare <v1> <v2> --stock <name>` runs A/B comparison (mocked)
7. `prompt-enhancer export <version>` writes file successfully
8. `prompt-enhancer export <nonexistent>` exits with code 1
9. `--iterations` flag correctly limits loop iterations
10. `--target` flag correctly sets score threshold
11. `--auto-approve` skips human checkpoints
12. `--dry-run` shows cost estimate without executing
13. `--yes` skips cost confirmation prompt
14. Rich progress panel updates during optimize (iteration, score, agent, cost)
15. Cost warning appears when total exceeds $5.00
16. Missing API keys produce clear error message
17. Invalid stock name produces clear error message
18. E2E test with all-mocked LLMs completes full optimize workflow
19. CLI entry point installs and executes correctly

---

## File List

| File | Purpose |
|------|---------|
| `src/prompt_enhancer/main.py` | Typer CLI app (5 commands) |
| `src/prompt_enhancer/utils/diff_utils.py` | Rich diff display utilities |
| `tests/test_main.py` | CLI command parsing and integration tests |
| `tests/test_utils/test_diff_utils.py` | Diff utility tests |
| `tests/test_e2e.py` | End-to-end integration test (all mocked) |

---

## Data Models

### CLI App Structure

```python
import typer
app = typer.Typer()

@app.command()
def optimize(
    stock_name: str,
    iterations: int = typer.Option(5, "--iterations", "-n"),
    target: float = typer.Option(85.0, "--target", "-t"),
    auto_approve: bool = typer.Option(False, "--auto-approve"),
    yes: bool = typer.Option(False, "--yes", "-y"),
    dry_run: bool = typer.Option(False, "--dry-run"),
): ...

@app.command()
def evaluate(
    stock_name: str,
    version: int | None = typer.Option(None, "--version", "-v"),
): ...

@app.command()
def history(
    limit: int | None = typer.Option(None, "--limit", "-l"),
    show_failures: bool = typer.Option(False, "--show-failures"),
): ...

@app.command()
def compare(
    v1: int,
    v2: int,
    stock: str | None = typer.Option(None, "--stock", "-s"),
): ...

@app.command()
def export(
    version: int,
    output: str | None = typer.Option(None, "--output", "-o"),
): ...
```

---

## Test Plan (TDD: Red-Green-Refactor)

### RED Phase — Write Failing Tests First

**CLI Command Tests:**
1. **test_optimize_command_basic**: Verify optimize runs with mocked graph
2. **test_optimize_iterations_flag**: Verify `--iterations` limits loop
3. **test_optimize_target_flag**: Verify `--target` sets threshold
4. **test_optimize_auto_approve**: Verify `--auto-approve` skips human checkpoints
5. **test_optimize_dry_run**: Verify `--dry-run` shows cost and exits
6. **test_optimize_yes_flag**: Verify `--yes` skips confirmation
7. **test_evaluate_command**: Verify evaluate displays score table
8. **test_evaluate_with_version**: Verify `--version` loads specific version
9. **test_history_command**: Verify history displays version table
10. **test_history_show_failures**: Verify `--show-failures` includes rejections
11. **test_history_empty_db**: Verify message when no versions exist
12. **test_compare_command**: Verify diff display between two versions
13. **test_compare_with_stock**: Verify A/B comparison with stock (mocked)
14. **test_compare_invalid_version**: Verify error for non-existent version
15. **test_export_command**: Verify file write
16. **test_export_invalid_version**: Verify exit code 1

**Rich UI Tests:**
17. **test_progress_panel_content**: Verify panel shows iteration, score, agent, cost
18. **test_score_table_format**: Verify 7-dimension table format
19. **test_cost_warning_threshold**: Verify warning at $5.00

**Diff Utility Tests:**
20. **test_show_diff**: Verify unified diff output
21. **test_show_side_by_side**: Verify side-by-side output

**Error Handling Tests:**
22. **test_missing_api_keys**: Verify clear error message
23. **test_auto_create_database**: Verify DB auto-initialization
24. **test_invalid_stock_name**: Verify clear error message

**E2E Integration Tests:**
25. **test_e2e_full_optimize_workflow**: All mocked LLMs, full loop to completion
26. **test_e2e_optimize_target_reached_first_eval**: Score >= target on first pass → finalize
27. **test_e2e_optimize_max_iterations**: Hit max iterations → finalize with best

### GREEN Phase — Implement CLI

Implement main.py, diff_utils.py.

### REFACTOR Phase

Extract display helpers, improve error message consistency.

---

## Risks

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Rich terminal compatibility issues | Low | Low | Test in common terminals (iTerm2, Terminal.app, VS Code) |
| CLI argument parsing edge cases | Low | Low | Comprehensive Typer test coverage |
| E2E test flakiness from mocking complexity | Medium | Medium | Simple, deterministic mock responses |
| Cost estimation accuracy | Medium | Low | Document estimates as approximate |
| LangGraph resume after crash | Low | Medium | SqliteSaver checkpointing, `thread_id` per session |

---

## Out of Scope

- Web UI / dashboard (CLI only in v1)
- REST API wrapper
- Batch optimization of multiple stocks
- Configuration file support (env-only in v1)
- Plugin system for custom agents
- Automated CI/CD pipeline
- Docker containerization
