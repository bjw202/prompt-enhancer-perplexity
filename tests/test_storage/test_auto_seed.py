"""Tests for auto-seed functionality in init_db."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from prompt_enhancer.storage.db import init_db
from prompt_enhancer.storage.prompt_store import get_prompt_version, list_versions


@pytest.fixture
def prompt_file(tmp_path: Path) -> Path:
    """Create a temporary prompt.md file."""
    prompt_file = tmp_path / "prompt.md"
    prompt_file.write_text("# Test Prompt\nThis is a test seed prompt.", encoding="utf-8")
    return prompt_file


def test_auto_seed_creates_version_zero(prompt_file: Path) -> None:
    """init_db must create version 0 from prompt.md when no versions exist."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        init_db(conn, prompt_path=prompt_file)

        pv = get_prompt_version(conn, 0)
        assert pv is not None
        assert pv.version == 0
        assert pv.prompt_text == "# Test Prompt\nThis is a test seed prompt."
        assert pv.is_champion is True
    finally:
        conn.close()


def test_auto_seed_sets_champion_flag(prompt_file: Path) -> None:
    """Auto-seeded version 0 must be set as champion."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        init_db(conn, prompt_path=prompt_file)

        versions = list_versions(conn)
        assert len(versions) == 1
        assert versions[0].is_champion is True
    finally:
        conn.close()


def test_auto_seed_skips_when_versions_exist(prompt_file: Path) -> None:
    """init_db must not seed again when prompt versions already exist."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        init_db(conn, prompt_path=prompt_file)

        # Call init_db again - should not create duplicate
        init_db(conn, prompt_path=prompt_file)

        versions = list_versions(conn)
        assert len(versions) == 1
    finally:
        conn.close()


def test_auto_seed_raises_when_prompt_file_missing() -> None:
    """init_db must raise FileNotFoundError when prompt_path does not exist."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        missing_path = Path("/nonexistent/path/prompt.md")
        with pytest.raises(FileNotFoundError):
            init_db(conn, prompt_path=missing_path)
    finally:
        conn.close()


def test_auto_seed_without_prompt_path_skips_seeding() -> None:
    """init_db without prompt_path must skip auto-seed gracefully."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        init_db(conn, prompt_path=None)  # No seeding

        versions = list_versions(conn)
        assert versions == []
    finally:
        conn.close()
