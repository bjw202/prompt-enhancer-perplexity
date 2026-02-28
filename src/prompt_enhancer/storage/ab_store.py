"""A/B test result CRUD operations for the storage layer.

All functions accept an open sqlite3.Connection as their first argument.
Callers are responsible for connection lifecycle management.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Literal

# Valid winner and position values matching CHECK constraints in the ab_results table
Winner = Literal["current", "new"]
PositionAWas = Literal["current", "new"]


def save_ab_result(
    conn: sqlite3.Connection,
    current_version_id: int,
    new_version_id: int,
    winner: Winner,
    current_score: float,
    new_score: float,
    margin: float,
    dimension_scores: dict[str, Any],
    reasoning: str | None,
    position_a_was: PositionAWas,
) -> int:
    """Insert a new A/B test result and return its row ID.

    Args:
        conn: An open SQLite connection.
        current_version_id: FK to prompt_versions.id for the current (champion) prompt.
        new_version_id: FK to prompt_versions.id for the new candidate prompt.
        winner: Which prompt won; must be 'current' or 'new'.
        current_score: Overall evaluation score for the current prompt [0-100].
        new_score: Overall evaluation score for the new prompt [0-100].
        margin: Score difference (new_score - current_score).
        dimension_scores: Per-dimension comparison dict; serialized as JSON.
        reasoning: Optional text explaining the judge's decision.
        position_a_was: Audit field for blind testing bias detection; 'current' or 'new'.

    Returns:
        The integer primary key (rowid) of the newly inserted row.

    Raises:
        sqlite3.IntegrityError: When winner or position_a_was has an invalid value,
            or when FK references do not exist.
    """
    dimension_scores_json = json.dumps(dimension_scores, ensure_ascii=False)

    cursor = conn.execute(
        """
        INSERT INTO ab_results
            (current_version_id, new_version_id, winner, current_score, new_score,
             margin, dimension_scores, reasoning, position_a_was)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            current_version_id,
            new_version_id,
            winner,
            current_score,
            new_score,
            margin,
            dimension_scores_json,
            reasoning,
            position_a_was,
        ),
    )
    conn.commit()
    return cursor.lastrowid  # type: ignore[return-value]


def get_ab_results(
    conn: sqlite3.Connection,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Retrieve recent A/B test results.

    Args:
        conn: An open SQLite connection.
        limit: Maximum number of records to return. Defaults to 10.

    Returns:
        A list of A/B result dictionaries ordered by insertion time descending.
        The dimension_scores field is deserialized from JSON to a Python dict.
    """
    rows = conn.execute(
        "SELECT * FROM ab_results ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()

    results: list[dict[str, Any]] = []
    for row in rows:
        entry: dict[str, Any] = dict(row)
        if entry.get("dimension_scores") is not None:
            entry["dimension_scores"] = json.loads(entry["dimension_scores"])
        results.append(entry)

    return results
