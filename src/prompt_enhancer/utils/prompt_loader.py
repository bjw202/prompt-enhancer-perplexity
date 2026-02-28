"""Prompt loading utilities for the Stock Analysis Prompt Enhancer.

Provides functions to load prompts from disk or the SQLite database,
and to inject stock names into prompt templates.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path


def load_prompt_from_file(path: str) -> str:
    """Load a prompt template from a file on disk.

    Args:
        path: Absolute or relative path to the prompt Markdown file.

    Returns:
        The full text content of the file as a string.

    Raises:
        FileNotFoundError: If ``path`` does not point to an existing file.
    """
    prompt_path = Path(path)
    if not prompt_path.exists():
        msg = f"Prompt file not found: {path}"
        raise FileNotFoundError(msg)
    return prompt_path.read_text(encoding="utf-8")


def load_prompt_from_db(
    conn: sqlite3.Connection,
    version: int | None = None,
) -> str:
    """Load a prompt from the SQLite database.

    When *version* is ``None`` the champion prompt (``is_champion=1``) is
    returned.  Otherwise the specific version number is fetched.

    Args:
        conn: An open, initialized SQLite connection.
        version: Prompt version number to load.  Pass ``None`` to load the
            current champion.

    Returns:
        The ``prompt_text`` column value as a string.

    Raises:
        ValueError: When no champion exists (version=None) or the requested
            version number is not found.
    """
    if version is None:
        row = conn.execute(
            "SELECT prompt_text FROM prompt_versions WHERE is_champion = 1 LIMIT 1"
        ).fetchone()
        if row is None:
            msg = "No champion prompt found in the database."
            raise ValueError(msg)
        return str(row[0])

    row = conn.execute(
        "SELECT prompt_text FROM prompt_versions WHERE version = ? LIMIT 1",
        (version,),
    ).fetchone()
    if row is None:
        msg = f"Prompt version {version} not found in the database."
        raise ValueError(msg)
    return str(row[0])


def inject_stock_name(prompt: str, stock_name: str) -> str:
    """Substitute stock name placeholders in a prompt template.

    Recognises two placeholder styles:

    * ``{stock_name}`` — Python-style format string placeholder.
    * ``〈종목명〉`` — Korean angle-bracket placeholder used in the seed prompt.

    Both are replaced with ``stock_name``.

    Args:
        prompt: The prompt template string that may contain placeholders.
        stock_name: The stock name to inject (e.g. ``"삼성전자"``).

    Returns:
        The prompt with all recognised placeholders replaced by *stock_name*.
    """
    result = prompt.replace("{stock_name}", stock_name)
    result = result.replace("〈종목명〉", stock_name)
    return result
