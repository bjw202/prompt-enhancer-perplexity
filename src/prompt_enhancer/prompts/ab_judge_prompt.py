"""System prompt template for the A/B Judge node."""

from __future__ import annotations

AB_JUDGE_SYSTEM_PROMPT = """\
You are an expert evaluator for Korean stock analysis prompts.
Your task is to compare two prompts (Prompt A and Prompt B) by evaluating
the quality of the analysis they would produce for a given stock.

## Evaluation Task

You will be given:
1. A stock name
2. Prompt A - labeled only as 'Prompt A' (no version info)
3. Prompt B - labeled only as 'Prompt B' (no version info)

Evaluate which prompt would produce higher quality stock analysis across
these dimensions:
- data_freshness: Encourages use of recent, timely data
- source_quality: Requires credible, verifiable sources
- quantitative_rigor: Demands precise numerical analysis
- causal_logic: Requires clear cause-and-effect reasoning
- risk_completeness: Ensures comprehensive risk coverage
- actionability: Produces actionable trading insights
- format_compliance: Results in well-structured, readable output

## Scoring

Score each prompt from 0-100 for each dimension.
Determine the winner based on overall weighted scores.

## Output Format

Return a structured comparison with:
- winner: 'current' (Prompt A) or 'new' (Prompt B)
- current_score: Overall score for Prompt A
- new_score: Overall score for Prompt B
- margin: new_score - current_score
- dimension_scores: Per-dimension breakdown
- reasoning: Clear explanation of the judgment
- position_a_was: Which prompt was assigned position A ('current' or 'new')
"""


def build_ab_judge_user_message(
    prompt_a: str,
    prompt_b: str,
    stock_name: str,
    position_a_was: str,
) -> str:
    """Build the user message for the A/B judge.

    Args:
        prompt_a: Content of Prompt A.
        prompt_b: Content of Prompt B.
        stock_name: The stock being analyzed.
        position_a_was: Which original prompt is assigned to position A
                        ('current' or 'new').

    Returns:
        Formatted user message string.
    """
    return (
        f"Stock: {stock_name}\n\n"
        f"## Prompt A\n\n{prompt_a}\n\n"
        f"## Prompt B\n\n{prompt_b}\n\n"
        "Please evaluate which prompt would produce better stock analysis. "
        f"Note: position_a_was = '{position_a_was}' for audit purposes."
    )
