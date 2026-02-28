"""Score calculation and comparison utilities for Critique evaluation."""

from prompt_enhancer.state import DIMENSION_WEIGHTS, Critique


def calculate_weighted_score(scores: dict[str, int]) -> float:
    """Apply DIMENSION_WEIGHTS to dimension scores and return a 0-100 float.

    Args:
        scores: Mapping of dimension name to integer score [1-10].

    Returns:
        Weighted overall score in the range [0.0, 100.0].
    """
    weighted_sum = sum(
        scores[dim] * DIMENSION_WEIGHTS[dim]
        for dim in DIMENSION_WEIGHTS
        if dim in scores
    )
    return weighted_sum * 10.0


def format_score_breakdown(critique: Critique) -> str:
    """Return a human-readable table of dimension scores.

    Args:
        critique: Evaluated Critique model instance.

    Returns:
        Multi-line string with a per-dimension score table.
    """
    lines: list[str] = [
        "Score Breakdown",
        "-" * 50,
        f"{'Dimension':<25} {'Score':>5}  {'Weight':>6}  {'Weighted':>8}",
        "-" * 50,
    ]

    for dim, weight in DIMENSION_WEIGHTS.items():
        dim_score: int = getattr(critique, dim)
        weighted = dim_score * weight * 10
        lines.append(
            f"{dim:<25} {dim_score:>5}  {weight:>6.2f}  {weighted:>8.2f}"
        )

    lines.append("-" * 50)
    lines.append(f"{'Overall Score':<25} {critique.overall_score:>17.2f}")
    return "\n".join(lines)


def compare_critiques(old: Critique, new: Critique) -> dict[str, float]:
    """Compute per-dimension deltas between two Critique instances.

    Args:
        old: Previous Critique evaluation.
        new: Current Critique evaluation.

    Returns:
        Dict mapping dimension names (plus 'overall_score') to numeric delta.
        Positive values indicate improvement.
    """
    result: dict[str, float] = {}

    for dim in DIMENSION_WEIGHTS:
        old_val: int = getattr(old, dim)
        new_val: int = getattr(new, dim)
        result[dim] = float(new_val - old_val)

    result["overall_score"] = new.overall_score - old.overall_score
    return result
