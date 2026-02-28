"""Tests for prompt loading utilities."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from pathlib import Path

import pytest

from prompt_enhancer.storage.db import init_db
from prompt_enhancer.utils.prompt_loader import (
    inject_stock_name,
    load_prompt_from_db,
    load_prompt_from_file,
)


@pytest.fixture
def sample_prompt_file(tmp_path: Path) -> Path:
    """Create a temporary prompt markdown file."""
    prompt_file = tmp_path / "prompt.md"
    prompt_file.write_text(
        "Analyze 〈종목명〉 stock for trading opportunities.\n"
        "Look at {stock_name} recent performance.",
        encoding="utf-8",
    )
    return prompt_file


@pytest.fixture
def db_with_champion() -> Generator[sqlite3.Connection]:
    """In-memory SQLite database with a champion prompt."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    init_db(conn)
    conn.execute(
        "INSERT INTO prompt_versions (version, prompt_text, is_champion, char_count) "
        "VALUES (1, 'Champion prompt text for 〈종목명〉.', 1, 32)"
    )
    conn.commit()
    yield conn
    conn.close()


@pytest.fixture
def db_with_multiple_versions() -> Generator[sqlite3.Connection]:
    """In-memory SQLite database with multiple prompt versions."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    init_db(conn)
    conn.execute(
        "INSERT INTO prompt_versions (version, prompt_text, is_champion, char_count) "
        "VALUES (1, 'Version 1 prompt.', 0, 16)"
    )
    conn.execute(
        "INSERT INTO prompt_versions (version, prompt_text, is_champion, char_count) "
        "VALUES (2, 'Version 2 champion prompt.', 1, 26)"
    )
    conn.execute(
        "INSERT INTO prompt_versions (version, prompt_text, is_champion, char_count) "
        "VALUES (3, 'Version 3 latest prompt.', 0, 24)"
    )
    conn.commit()
    yield conn
    conn.close()


class TestLoadPromptFromFile:
    """Tests for load_prompt_from_file."""

    def test_reads_file_content(self, sample_prompt_file: Path) -> None:
        """Should return the complete content of the file."""
        content = load_prompt_from_file(str(sample_prompt_file))
        assert "종목명" in content
        assert "stock_name" in content

    def test_raises_for_missing_file(self, tmp_path: Path) -> None:
        """Should raise FileNotFoundError for non-existent path."""
        missing = tmp_path / "nonexistent.md"
        with pytest.raises(FileNotFoundError):
            load_prompt_from_file(str(missing))

    def test_returns_str(self, sample_prompt_file: Path) -> None:
        """Return value must be a string."""
        content = load_prompt_from_file(str(sample_prompt_file))
        assert isinstance(content, str)


class TestLoadPromptFromDb:
    """Tests for load_prompt_from_db."""

    def test_loads_champion_when_version_is_none(
        self, db_with_champion: sqlite3.Connection
    ) -> None:
        """Should return champion prompt when version=None."""
        content = load_prompt_from_db(db_with_champion)
        assert content == "Champion prompt text for 〈종목명〉."

    def test_loads_specific_version(
        self, db_with_multiple_versions: sqlite3.Connection
    ) -> None:
        """Should return the prompt for the requested version number."""
        content = load_prompt_from_db(db_with_multiple_versions, version=3)
        assert content == "Version 3 latest prompt."

    def test_loads_version_1(
        self, db_with_multiple_versions: sqlite3.Connection
    ) -> None:
        """Should return version 1 prompt when version=1 requested."""
        content = load_prompt_from_db(db_with_multiple_versions, version=1)
        assert content == "Version 1 prompt."

    def test_returns_str(self, db_with_champion: sqlite3.Connection) -> None:
        """Return value must be a string."""
        result = load_prompt_from_db(db_with_champion)
        assert isinstance(result, str)

    def test_raises_when_no_champion_found(self) -> None:
        """Should raise ValueError when no champion exists."""
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        init_db(conn)
        # Do not insert any champion
        with pytest.raises(ValueError, match="champion"):
            load_prompt_from_db(conn)
        conn.close()

    def test_raises_when_version_not_found(
        self, db_with_multiple_versions: sqlite3.Connection
    ) -> None:
        """Should raise ValueError when the requested version does not exist."""
        with pytest.raises(ValueError, match="version"):
            load_prompt_from_db(db_with_multiple_versions, version=99)


class TestInjectStockName:
    """Tests for inject_stock_name."""

    def test_replaces_curly_brace_placeholder(self) -> None:
        """Should substitute {stock_name} with the provided stock name."""
        prompt = "Analyze {stock_name} for trading."
        result = inject_stock_name(prompt, "삼성전자")
        assert result == "Analyze 삼성전자 for trading."

    def test_replaces_korean_angle_bracket_placeholder(self) -> None:
        """Should substitute 〈종목명〉 with the provided stock name."""
        prompt = "〈종목명〉에 대한 분석을 수행하라."
        result = inject_stock_name(prompt, "카카오")
        assert result == "카카오에 대한 분석을 수행하라."

    def test_replaces_both_placeholders(self) -> None:
        """Should replace both placeholder types in the same template."""
        prompt = "〈종목명〉 또는 {stock_name}을 분석하라."
        result = inject_stock_name(prompt, "LG전자")
        assert result == "LG전자 또는 LG전자을 분석하라."

    def test_no_placeholder_returns_unchanged(self) -> None:
        """Should return the original prompt when no placeholder is found."""
        prompt = "Generic analysis prompt without any placeholder."
        result = inject_stock_name(prompt, "AAPL")
        assert result == prompt

    def test_returns_str(self) -> None:
        """Return value must be a string."""
        result = inject_stock_name("{stock_name}", "TSLA")
        assert isinstance(result, str)
