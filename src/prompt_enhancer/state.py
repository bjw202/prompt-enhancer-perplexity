"""Pydantic v2 state models for the Stock Analysis Prompt Enhancer."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Dimension weights for Critique score calculation
DIMENSION_WEIGHTS = {
    "data_freshness": 0.20,
    "source_quality": 0.15,
    "quantitative_rigor": 0.20,
    "causal_logic": 0.15,
    "risk_completeness": 0.10,
    "actionability": 0.10,
    "format_compliance": 0.10,
}


class Critique(BaseModel):
    """Investigator evaluation of analysis quality across 7 dimensions."""

    data_freshness: int = Field(..., description="Data freshness score [1-10]")
    source_quality: int = Field(..., description="Source quality score [1-10]")
    quantitative_rigor: int = Field(..., description="Quantitative rigor score [1-10]")
    causal_logic: int = Field(..., description="Causal logic score [1-10]")
    risk_completeness: int = Field(..., description="Risk completeness score [1-10]")
    actionability: int = Field(..., description="Actionability score [1-10]")
    format_compliance: int = Field(..., description="Format compliance score [1-10]")
    overall_score: float = Field(
        ..., ge=0, le=100, description="Computed weighted overall score [0-100]"
    )
    strengths: list[str] = Field(..., min_length=1, description="Identified strengths")
    weaknesses: list[str] = Field(..., min_length=1, description="Identified weaknesses")
    improvement_priorities: list[str] = Field(
        ..., min_length=1, description="Priority improvements"
    )

    @model_validator(mode="before")
    @classmethod
    def clamp_dimension_scores(cls, data: dict[str, Any]) -> dict[str, Any]:
        """Clamp all dimension scores to [1, 10] range."""
        for key in DIMENSION_WEIGHTS:
            if key in data:
                data[key] = max(1, min(10, data[key]))
        return data

    @model_validator(mode="before")
    @classmethod
    def compute_overall_score(cls, data: dict[str, Any]) -> dict[str, Any]:
        """Compute overall_score from dimension scores if not provided."""
        if not data.get("overall_score"):
            scores = {
                key: data.get(key, 5) for key in DIMENSION_WEIGHTS
            }
            weighted_sum = sum(scores[k] * DIMENSION_WEIGHTS[k] for k in DIMENSION_WEIGHTS)
            data["overall_score"] = weighted_sum * 10
        return data


class GuardianVerdict(BaseModel):
    """Guardian decision on whether to approve a prompt change."""

    verdict: Literal["APPROVE", "REJECT"]
    violations: list[str] = Field(
        default_factory=list, description="Rule violations (empty if APPROVE)"
    )
    rationale: str = Field(..., description="Explanation of the decision")

    @model_validator(mode="after")
    def reject_requires_violations(self) -> GuardianVerdict:
        """Ensure REJECT verdict has non-empty violations list."""
        if self.verdict == "REJECT" and not self.violations:
            msg = "REJECT verdict requires at least one violation"
            raise ValueError(msg)
        if self.verdict == "APPROVE" and self.violations:
            self.violations = []
        return self


class ABResult(BaseModel):
    """A/B test comparison result between current and new prompts."""

    winner: Literal["current", "new"]
    current_score: float = Field(..., ge=0, le=100, description="Overall score for current prompt")
    new_score: float = Field(..., ge=0, le=100, description="Overall score for new prompt")
    margin: float = Field(..., description="Score difference (new - current)")
    dimension_scores: dict[str, dict[str, Any]] = Field(
        default_factory=dict, description="Per-dimension comparison"
    )
    reasoning: str = Field(..., description="Judge rationale for the decision")
    position_a_was: Literal["current", "new"] = Field(
        ..., description="Audit field for bias detection"
    )


class FailureRecord(BaseModel):
    """Record of a failed optimization attempt."""

    change_description: str = Field(..., description="What was changed")
    failure_reason: Literal[
        "guardian_reject", "ab_loss", "human_reject", "near_miss", "duplicate"
    ] = Field(..., description="Reason for failure")
    iteration: int = Field(..., ge=0, description="Which iteration this occurred")
    details: str | None = Field(None, description="Additional context")
    created_at: datetime = Field(default_factory=datetime.now, description="Timestamp of failure")


class PromptVersion(BaseModel):
    """Versioned prompt record for tracking changes."""

    id: int | None = Field(None, description="Database primary key")
    version: int = Field(..., ge=0, description="Version number")
    prompt_text: str = Field(..., min_length=1, description="Full prompt content")
    change_log: list[dict[str, Any]] | None = Field(
        None, description="List of {change, reason} entries"
    )
    parent_version: int | None = Field(None, ge=1, description="Parent version reference")
    overall_score: float | None = Field(None, ge=0, le=100, description="Evaluation score")
    is_champion: bool = Field(default=False, description="Whether this is the active version")
    char_count: int = Field(..., ge=0, description="Character count of prompt_text")
    created_at: datetime | None = Field(None, description="Creation timestamp")

    @model_validator(mode="before")
    @classmethod
    def compute_char_count(cls, data: dict[str, Any]) -> dict[str, Any]:
        """Auto-compute char_count from prompt_text if not provided."""
        if data.get("char_count") is None:
            prompt_text = data.get("prompt_text", "")
            data["char_count"] = len(prompt_text)
        return data


class GraphState(BaseModel):
    """Complete state for the LangGraph prompt optimization workflow."""

    # Core inputs
    stock_name: str = Field(..., min_length=1, description="Target stock for analysis")
    current_prompt: str = Field(..., min_length=1, description="Active prompt text")

    # Analysis results
    current_analysis: str = Field(default="", description="Latest Analyst output")
    current_critique: Critique | None = Field(None, description="Latest Investor evaluation")
    optimized_prompt: str | None = Field(None, description="Optimizer output")
    guardian_verdict: GuardianVerdict | None = Field(None, description="Guardian decision")
    ab_result: ABResult | None = Field(None, description="A/B comparison result")

    # Version tracking
    champion_version: int = Field(default=1, ge=1, description="Current best version number")

    # Loop control
    iteration: int = Field(default=0, ge=0, description="Current loop iteration")
    max_iterations: int = Field(default=5, ge=1, description="Loop limit")
    target_score: float = Field(default=85.0, ge=0, le=100, description="Success threshold")

    # Score tracking
    best_score: float = Field(default=0.0, ge=0, le=100, description="Highest score seen")
    best_prompt: str = Field(default="", description="Prompt text with highest score")

    # Failure tracking
    failure_history: list[FailureRecord] = Field(
        default_factory=list, description="Recent failures"
    )
    consecutive_guardian_rejects: int = Field(
        default=0, ge=0, description="Guardian rejection counter"
    )

    # Cost tracking
    total_cost_usd: float = Field(default=0.0, ge=0, description="Cumulative API cost")

    # LangGraph message history
    messages: list[Any] = Field(default_factory=list, description="LangGraph message history")

    model_config = ConfigDict(arbitrary_types_allowed=True)
