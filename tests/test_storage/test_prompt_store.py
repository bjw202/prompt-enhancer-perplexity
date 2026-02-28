"""Tests for prompt version CRUD operations."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator

import pytest

from prompt_enhancer.state import PromptVersion
from prompt_enhancer.storage.db import init_db
from prompt_enhancer.storage.prompt_store import (
    get_champion_version,
    get_prompt_version,
    list_versions,
    promote_version,
    save_prompt_version,
)


@pytest.fixture
def db_conn() -> Generator[sqlite3.Connection]:
    """Provide an initialized in-memory SQLite connection."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    init_db(conn)
    yield conn
    conn.close()


def test_save_and_get_prompt_version_round_trip(db_conn: sqlite3.Connection) -> None:
    """save_prompt_version then get_prompt_version must return identical data."""
    row_id = save_prompt_version(
        conn=db_conn,
        version=1,
        prompt_text="Analyze the stock carefully.",
        change_log=[{"change": "Initial", "reason": "Baseline"}],
        parent_version=None,
        score=75.5,
    )

    assert row_id == 1

    pv = get_prompt_version(db_conn, 1)
    assert pv is not None
    assert isinstance(pv, PromptVersion)
    assert pv.version == 1
    assert pv.prompt_text == "Analyze the stock carefully."
    assert pv.overall_score == 75.5
    assert pv.char_count == len("Analyze the stock carefully.")
    assert pv.is_champion is False  # Default not champion


def test_get_prompt_version_returns_none_for_missing(db_conn: sqlite3.Connection) -> None:
    """get_prompt_version must return None for a version that does not exist."""
    result = get_prompt_version(db_conn, 999)
    assert result is None


def test_save_prompt_version_without_change_log(db_conn: sqlite3.Connection) -> None:
    """save_prompt_version must work when change_log is None."""
    row_id = save_prompt_version(
        conn=db_conn,
        version=1,
        prompt_text="Simple prompt.",
        change_log=None,
        parent_version=None,
        score=None,
    )
    assert row_id == 1

    pv = get_prompt_version(db_conn, 1)
    assert pv is not None
    assert pv.change_log is None
    assert pv.overall_score is None


def test_promote_version_sets_champion_flag(db_conn: sqlite3.Connection) -> None:
    """promote_version must set is_champion=1 for target and 0 for all others."""
    save_prompt_version(
        conn=db_conn, version=1, prompt_text="v1", change_log=None, parent_version=None, score=60.0
    )
    save_prompt_version(
        conn=db_conn, version=2, prompt_text="v2", change_log=None, parent_version=None, score=70.0
    )
    save_prompt_version(
        conn=db_conn, version=3, prompt_text="v3", change_log=None, parent_version=None, score=80.0
    )

    promote_version(db_conn, 2)

    v1 = get_prompt_version(db_conn, 1)
    v2 = get_prompt_version(db_conn, 2)
    v3 = get_prompt_version(db_conn, 3)
    assert v1 is not None and v1.is_champion is False
    assert v2 is not None and v2.is_champion is True
    assert v3 is not None and v3.is_champion is False


def test_get_champion_version_returns_champion(db_conn: sqlite3.Connection) -> None:
    """get_champion_version must return the version marked as champion."""
    save_prompt_version(
        conn=db_conn, version=1, prompt_text="v1", change_log=None, parent_version=None, score=60.0
    )
    save_prompt_version(
        conn=db_conn, version=2, prompt_text="v2", change_log=None, parent_version=None, score=80.0
    )
    promote_version(db_conn, 2)

    champion = get_champion_version(db_conn)
    assert champion.version == 2
    assert champion.is_champion is True


def test_get_champion_version_raises_when_no_champion(db_conn: sqlite3.Connection) -> None:
    """get_champion_version must raise ValueError when no champion exists."""
    with pytest.raises(ValueError, match="No champion version"):
        get_champion_version(db_conn)


def test_list_versions_reverse_chronological(db_conn: sqlite3.Connection) -> None:
    """list_versions must return versions in reverse chronological (insertion) order."""
    save_prompt_version(
        conn=db_conn, version=1, prompt_text="v1", change_log=None, parent_version=None, score=60.0
    )
    save_prompt_version(
        conn=db_conn, version=2, prompt_text="v2", change_log=None, parent_version=None, score=70.0
    )
    save_prompt_version(
        conn=db_conn, version=3, prompt_text="v3", change_log=None, parent_version=None, score=80.0
    )

    versions = list_versions(db_conn)
    assert len(versions) == 3
    # Reverse order: highest version first
    assert versions[0].version == 3
    assert versions[1].version == 2
    assert versions[2].version == 1


def test_list_versions_with_limit(db_conn: sqlite3.Connection) -> None:
    """list_versions must respect the limit parameter."""
    for i in range(1, 6):
        save_prompt_version(
            conn=db_conn,
            version=i,
            prompt_text=f"v{i}",
            change_log=None,
            parent_version=None,
            score=float(i * 10),
        )

    versions = list_versions(db_conn, limit=3)
    assert len(versions) == 3


def test_list_versions_empty_db(db_conn: sqlite3.Connection) -> None:
    """list_versions must return an empty list when no versions exist."""
    versions = list_versions(db_conn)
    assert versions == []


def test_save_prompt_version_with_parent_version(db_conn: sqlite3.Connection) -> None:
    """save_prompt_version must store parent_version reference correctly."""
    save_prompt_version(
        conn=db_conn, version=1, prompt_text="v1", change_log=None, parent_version=None, score=None
    )
    save_prompt_version(
        conn=db_conn, version=2, prompt_text="v2", change_log=None, parent_version=1, score=None
    )

    pv2 = get_prompt_version(db_conn, 2)
    assert pv2 is not None
    assert pv2.parent_version == 1
