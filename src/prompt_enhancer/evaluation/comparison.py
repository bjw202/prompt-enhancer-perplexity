"""A/B comparison logic for prompt evaluation."""

from __future__ import annotations

from typing import Any

from prompt_enhancer.state import ABResult


def prepare_ab_inputs(
    current_prompt: str,
    new_prompt: str,
    stock_name: str,
) -> dict[str, str]:
    """Prepare inputs for an A/B judge run.

    Run 1: current -> Prompt A, new -> Prompt B (position_a_was='current')

    Args:
        current_prompt: The current champion prompt text.
        new_prompt: The new candidate prompt text.
        stock_name: The stock name for analysis context.

    Returns:
        Dict with prompt_a, prompt_b, stock_name, prompt_a_label, prompt_b_label.
    """
    return {
        "prompt_a": current_prompt,
        "prompt_b": new_prompt,
        "stock_name": stock_name,
        "prompt_a_label": "Prompt A",
        "prompt_b_label": "Prompt B",
        "position_a_was": "current",
    }


def aggregate_double_run(run1: ABResult, run2: ABResult) -> ABResult:
    """Aggregate two A/B run results into a single consensus result.

    New prompt must win BOTH runs to be declared the winner.
    If results are split, 'current' wins (conservative bias).

    Args:
        run1: First run result (position_a_was='current').
        run2: Second run result (position_a_was='new', positions swapped).

    Returns:
        Aggregated ABResult with consensus winner and averaged scores.
    """
    # New must win BOTH runs to be promoted
    new_wins_both = run1.winner == "new" and run2.winner == "new"

    # Average scores across both runs
    avg_current_score = (run1.current_score + run2.current_score) / 2.0
    avg_new_score = (run1.new_score + run2.new_score) / 2.0
    avg_margin = (run1.margin + run2.margin) / 2.0

    winner: str = "new" if new_wins_both else "current"

    # Combine dimension scores (average)
    combined_dimensions: dict[str, Any] = {}
    all_dims = set(run1.dimension_scores.keys()) | set(run2.dimension_scores.keys())
    for dim in all_dims:
        r1_dim = run1.dimension_scores.get(dim, {})
        r2_dim = run2.dimension_scores.get(dim, {})
        combined_dimensions[dim] = {
            "current": (
                (float(r1_dim.get("current", 0)) + float(r2_dim.get("current", 0))) / 2.0
            ),
            "new": (
                (float(r1_dim.get("new", 0)) + float(r2_dim.get("new", 0))) / 2.0
            ),
        }

    reasoning = (
        f"Double-run aggregate: run1={run1.winner}, run2={run2.winner}. "
        f"New wins both: {new_wins_both}. "
        f"Average margin: {avg_margin:.2f}."
    )

    return ABResult(
        winner=winner,
        current_score=avg_current_score,
        new_score=avg_new_score,
        margin=avg_margin,
        dimension_scores=combined_dimensions,
        reasoning=reasoning,
        position_a_was=run1.position_a_was,  # Preserve run1's position for audit
    )


def check_promotion_criteria(ab_result: ABResult, min_margin: float = 2.0) -> bool:
    """Determine if the new prompt meets the promotion criteria.

    Criteria:
    - winner must be 'new'
    - margin must be >= min_margin (default: +2 points)

    Args:
        ab_result: The aggregated A/B result.
        min_margin: Minimum score margin required for promotion.

    Returns:
        True if the new prompt should be promoted, False otherwise.
    """
    if ab_result.winner != "new":
        return False
    return ab_result.margin >= min_margin
