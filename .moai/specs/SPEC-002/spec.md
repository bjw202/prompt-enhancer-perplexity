# SPEC-002: Storage Layer

| Field | Value |
|-------|-------|
| SPEC ID | SPEC-002 |
| Title | Storage Layer |
| Status | Draft |
| Date | 2026-02-28 |
| Author | manager-spec |
| Dependencies | SPEC-001 (state models, config) |
| Phase | Phase 1 |

---

## Overview

SQLite-based persistence layer for prompt versions, evaluations, failure records, and A/B results. Uses raw SQL with typed Python helper functions (no ORM). Provides schema initialization, CRUD operations, and auto-seeding from `docs/prompt.md`.

---

## Requirements (EARS Format)

### R-002-01: Database Schema

The system shall create 4 tables with the following schemas:

**prompt_versions**:
- `id INTEGER PRIMARY KEY AUTOINCREMENT`
- `version INTEGER NOT NULL UNIQUE`
- `prompt_text TEXT NOT NULL`
- `change_log TEXT` — JSON string
- `parent_version INTEGER REFERENCES prompt_versions(id)`
- `overall_score REAL`
- `is_champion INTEGER NOT NULL DEFAULT 0` — boolean flag
- `char_count INTEGER NOT NULL`
- `created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`

**evaluations**:
- `id INTEGER PRIMARY KEY AUTOINCREMENT`
- `prompt_version_id INTEGER NOT NULL REFERENCES prompt_versions(id)`
- `stock_name TEXT NOT NULL`
- `analysis_output TEXT NOT NULL`
- `scores TEXT NOT NULL` — JSON (7-dimension scores)
- `overall_score REAL NOT NULL`
- `critique_text TEXT`
- `evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`

**failures**:
- `id INTEGER PRIMARY KEY AUTOINCREMENT`
- `prompt_version_id INTEGER REFERENCES prompt_versions(id)`
- `change_description TEXT NOT NULL`
- `failure_reason TEXT NOT NULL CHECK(failure_reason IN ('guardian_reject', 'ab_loss', 'human_reject', 'near_miss', 'duplicate'))`
- `iteration INTEGER NOT NULL`
- `details TEXT`
- `created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`

**ab_results**:
- `id INTEGER PRIMARY KEY AUTOINCREMENT`
- `current_version_id INTEGER NOT NULL REFERENCES prompt_versions(id)`
- `new_version_id INTEGER NOT NULL REFERENCES prompt_versions(id)`
- `winner TEXT NOT NULL CHECK(winner IN ('current', 'new'))`
- `current_score REAL NOT NULL`
- `new_score REAL NOT NULL`
- `margin REAL NOT NULL`
- `dimension_scores TEXT NOT NULL` — JSON
- `reasoning TEXT`
- `position_a_was TEXT NOT NULL CHECK(position_a_was IN ('current', 'new'))`
- `tested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`

### R-002-02: Database Initialization

**When** `init_db()` is called, the system **shall**:
1. Create the database file if it does not exist
2. Enable WAL mode: `PRAGMA journal_mode=WAL`
3. Enable foreign keys: `PRAGMA foreign_keys=ON`
4. Create all 4 tables if they do not exist
5. Set `PRAGMA user_version` for schema versioning
6. Create indexes on: `prompt_versions(version)`, `evaluations(stock_name)`, `evaluations(overall_score)`, `failures(prompt_version_id)`

### R-002-03: Auto-Seed Initial Prompt

**When** the database is initialized and no prompt versions exist, the system **shall**:
1. Read `docs/prompt.md`
2. Insert it as version 0 with `is_champion=1`
3. Compute and store `char_count`

**If** `docs/prompt.md` does not exist, the system **shall** raise a clear error: "Seed prompt file not found at docs/prompt.md"

### R-002-04: Prompt Store Operations

The system shall provide typed helper functions:
- `save_prompt_version(version, prompt_text, change_log, parent_version, score) -> int` — returns row id
- `get_prompt_version(version: int) -> PromptVersion | None`
- `get_champion_version() -> PromptVersion` — returns the `is_champion=1` version
- `promote_version(version: int)` — sets `is_champion=1` for target, `is_champion=0` for all others
- `list_versions(limit: int | None = None) -> list[PromptVersion]` — reverse chronological

### R-002-05: Evaluation Store Operations

The system shall provide:
- `save_evaluation(prompt_version_id, stock_name, analysis_output, scores, overall_score, critique_text) -> int`
- `get_evaluations_for_version(prompt_version_id: int) -> list[dict]`
- `get_latest_evaluation(prompt_version_id: int) -> dict | None`

### R-002-06: Failure Store Operations

The system shall provide:
- `save_failure(prompt_version_id, change_description, failure_reason, iteration, details) -> int`
- `load_failure_history(limit: int = 20) -> list[FailureRecord]` — most recent first
- `get_failures_for_version(prompt_version_id: int) -> list[FailureRecord]`

### R-002-07: A/B Result Store Operations

The system shall provide:
- `save_ab_result(current_version_id, new_version_id, winner, current_score, new_score, margin, dimension_scores, reasoning, position_a_was) -> int`
- `get_ab_results(limit: int = 10) -> list[dict]`

### R-002-08: Connection Management

**When** database operations are performed, the system **shall** use context managers for connection lifecycle. **While** a connection is active, the system **shall** use parameterized queries (never string formatting) to prevent SQL injection.

---

## Acceptance Criteria

1. `init_db()` creates all 4 tables with correct schema
2. WAL mode is enabled after initialization
3. Foreign keys are enforced (inserting evaluation with invalid `prompt_version_id` fails)
4. `failure_reason` CHECK constraint rejects invalid values
5. `winner` CHECK constraint rejects values other than 'current' or 'new'
6. `position_a_was` CHECK constraint rejects values other than 'current' or 'new'
7. Auto-seed inserts `docs/prompt.md` as version 0 with `is_champion=1`
8. `save_prompt_version` + `get_prompt_version` round-trips correctly
9. `promote_version` updates champion flag correctly (only one champion at a time)
10. `load_failure_history(limit=5)` returns at most 5 records, newest first
11. All operations work with in-memory SQLite (`:memory:`) for testing
12. `get_champion_version()` raises `ValueError` when no champion exists (after manual DB corruption)
13. Indexes are created on specified columns
14. `char_count` is correctly computed and stored on save

---

## File List

| File | Purpose |
|------|---------|
| `src/prompt_enhancer/storage/__init__.py` | Storage package init, exports `init_db` |
| `src/prompt_enhancer/storage/db.py` | Database connection, schema creation, `init_db()` |
| `src/prompt_enhancer/storage/prompt_store.py` | Prompt version CRUD operations |
| `src/prompt_enhancer/storage/evaluation_store.py` | Evaluation CRUD operations |
| `src/prompt_enhancer/storage/failure_store.py` | Failure record CRUD operations |
| `src/prompt_enhancer/storage/ab_store.py` | A/B result CRUD operations |
| `tests/test_storage/__init__.py` | Test package init |
| `tests/test_storage/test_db.py` | Schema creation, init_db tests |
| `tests/test_storage/test_prompt_store.py` | Prompt CRUD tests |
| `tests/test_storage/test_evaluation_store.py` | Evaluation CRUD tests |
| `tests/test_storage/test_failure_store.py` | Failure CRUD tests |
| `tests/test_storage/test_ab_store.py` | A/B result CRUD tests |

---

## Data Models

Uses `PromptVersion` and `FailureRecord` from SPEC-001 `state.py` for typed returns.

### SQL Schema Constants

Schema SQL strings defined as module-level constants in `db.py` for testability.

---

## Test Plan (TDD: Red-Green-Refactor)

### RED Phase — Write Failing Tests First

1. **test_init_db_creates_tables**: Verify all 4 tables exist after `init_db()`
2. **test_init_db_wal_mode**: Verify WAL mode is active
3. **test_init_db_foreign_keys**: Verify foreign key enforcement
4. **test_auto_seed_from_prompt_file**: Verify version 0 is created from `docs/prompt.md`
5. **test_auto_seed_skips_when_versions_exist**: Verify seed is not duplicated
6. **test_save_and_get_prompt_version**: Round-trip CRUD
7. **test_promote_version**: Verify champion flag toggling
8. **test_list_versions_reverse_chronological**: Verify ordering
9. **test_save_and_get_evaluation**: Round-trip CRUD
10. **test_save_failure_with_valid_reason**: Verify CHECK constraint passes
11. **test_save_failure_with_invalid_reason**: Verify CHECK constraint rejects
12. **test_load_failure_history_limit**: Verify limit parameter
13. **test_save_and_get_ab_result**: Round-trip CRUD with `position_a_was` audit field
14. **test_foreign_key_violation**: Verify FK constraint on evaluations
15. **test_indexes_created**: Verify index existence
16. **test_parameterized_queries**: Verify no SQL injection vulnerability

### GREEN Phase — Implement Storage

Implement each store module to pass its tests.

### REFACTOR Phase — Extract Common Patterns

Extract connection management, query execution helpers.

---

## Risks

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| SQLite concurrent access from multiple terminals | Low | Medium | WAL mode + advisory lock documentation |
| Schema migration needed in future | Medium | Low | `PRAGMA user_version` tracks schema version |
| Large prompt texts affecting performance | Low | Low | TEXT type has no size limit in SQLite |
| `docs/prompt.md` missing at seed time | Low | High | Clear error message with path |

---

## Out of Scope

- ORM integration (SQLAlchemy, Tortoise, etc.)
- Database migrations (beyond `user_version` tracking)
- Multi-user / concurrent write support
- Remote database backends
- Data export/import utilities
