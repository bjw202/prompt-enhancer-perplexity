"""Evaluation CRUD operations for the storage layer.

All functions accept an open sqlite3.Connection as their first argument.
Callers are responsible for connection lifecycle management.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any


def save_evaluation(
    conn: sqlite3.Connection,
    prompt_version_id: int,
    stock_name: str,
    analysis_output: str,
    scores: dict[str, Any],
    overall_score: float,
    critique_text: str | None,
) -> int:
    """Insert a new evaluation record and return its row ID.

    Args:
        conn: An open SQLite connection.
        prompt_version_id: FK reference to prompt_versions.id.
        stock_name: Name of the stock that was analyzed.
        analysis_output: Full text of the analysis output.
        scores: Dictionary of dimension scores; serialized as JSON.
        overall_score: Computed overall evaluation score [0-100].
        critique_text: Optional textual critique from the Investigator.

    Returns:
        The integer primary key (rowid) of the newly inserted row.

    Raises:
        sqlite3.IntegrityError: When prompt_version_id does not reference an existing row.
    """
    scores_json = json.dumps(scores, ensure_ascii=False)

    cursor = conn.execute(
        """
        INSERT INTO evaluations
            (prompt_version_id, stock_name, analysis_output, scores, overall_score, critique_text)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            prompt_version_id,
            stock_name,
            analysis_output,
            scores_json,
            overall_score,
            critique_text,
        ),
    )
    conn.commit()
    return cursor.lastrowid  # type: ignore[return-value]


def _row_to_eval_dict(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a sqlite3.Row from evaluations to a plain dictionary.

    Deserializes the JSON-encoded scores field back to a Python dict.

    Args:
        row: A row from the evaluations table.

    Returns:
        A dictionary with all evaluation fields.
    """
    result: dict[str, Any] = dict(row)
    if result.get("scores") is not None:
        result["scores"] = json.loads(result["scores"])
    return result


def get_evaluations_for_version(
    conn: sqlite3.Connection,
    prompt_version_id: int,
) -> list[dict[str, Any]]:
    """Retrieve all evaluations for a given prompt version.

    Args:
        conn: An open SQLite connection.
        prompt_version_id: The prompt version primary key to filter by.

    Returns:
        A list of evaluation dictionaries, empty list if none found.
    """
    rows = conn.execute(
        "SELECT * FROM evaluations WHERE prompt_version_id = ? ORDER BY id ASC",
        (prompt_version_id,),
    ).fetchall()

    return [_row_to_eval_dict(row) for row in rows]


def get_latest_evaluation(
    conn: sqlite3.Connection,
    prompt_version_id: int,
) -> dict[str, Any] | None:
    """Retrieve the most recently saved evaluation for a prompt version.

    Args:
        conn: An open SQLite connection.
        prompt_version_id: The prompt version primary key to look up.

    Returns:
        A dictionary with the evaluation fields, or None if no evaluations exist.
    """
    row = conn.execute(
        "SELECT * FROM evaluations WHERE prompt_version_id = ? ORDER BY id DESC LIMIT 1",
        (prompt_version_id,),
    ).fetchone()

    if row is None:
        return None

    return _row_to_eval_dict(row)
