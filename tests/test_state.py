"""Unit tests for state models."""

import json
from datetime import datetime

import pytest
from pydantic import ValidationError

from prompt_enhancer.state import (
    ABResult,
    Critique,
    FailureRecord,
    GraphState,
    GuardianVerdict,
    PromptVersion,
)


class TestCritique:
    """Tests for Critique model."""

    def test_overall_score_all_10s(self, sample_critique_all_10s: Critique) -> None:
        """Test that all 10s produces overall_score of 100.0."""
        assert sample_critique_all_10s.overall_score == 100.0

    def test_overall_score_all_5s(self, sample_critique_all_5s: Critique) -> None:
        """Test that all 5s produces overall_score of 50.0."""
        assert sample_critique_all_5s.overall_score == 50.0

    def test_overall_score_all_1s(self, sample_critique_all_1s: Critique) -> None:
        """Test that all 1s produces overall_score of 10.0."""
        assert sample_critique_all_1s.overall_score == 10.0

    def test_overall_score_auto_compute(self) -> None:
        """Test that overall_score is auto-computed from dimension scores."""
        critique = Critique(
            data_freshness=8,
            source_quality=7,
            quantitative_rigor=9,
            causal_logic=6,
            risk_completeness=7,
            actionability=8,
            format_compliance=9,
            overall_score=0.0,  # Will be overridden
            strengths=["Good"],
            weaknesses=["Some gaps"],
            improvement_priorities=["Improve"],
        )
        expected = (
            8 * 0.20
            + 7 * 0.15
            + 9 * 0.20
            + 6 * 0.15
            + 7 * 0.10
            + 8 * 0.10
            + 9 * 0.10
        ) * 10
        assert critique.overall_score == pytest.approx(expected)

    def test_score_clamping_high_value(self) -> None:
        """Test that scores above 10 are clamped to 10."""
        # The field_validator clamps the value, so input of 15 becomes 10
        critique = Critique(
            data_freshness=15,  # Should be clamped to 10
            source_quality=10,
            quantitative_rigor=10,
            causal_logic=10,
            risk_completeness=10,
            actionability=10,
            format_compliance=10,
            overall_score=100.0,  # Provide valid overall_score
            strengths=["Test"],
            weaknesses=["Test"],
            improvement_priorities=["Test"],
        )
        assert critique.data_freshness == 10

    def test_score_clamping_low_value(self) -> None:
        """Test that scores below 1 are clamped to 1."""
        critique = Critique(
            data_freshness=-5,  # Should be clamped to 1
            source_quality=5,
            quantitative_rigor=5,
            causal_logic=5,
            risk_completeness=5,
            actionability=5,
            format_compliance=5,
            overall_score=50.0,
            strengths=["Test"],
            weaknesses=["Test"],
            improvement_priorities=["Test"],
        )
        assert critique.data_freshness == 1

    def test_requires_nonempty_strengths(self) -> None:
        """Test that strengths cannot be empty."""
        with pytest.raises(ValidationError):
            Critique(
                data_freshness=5,
                source_quality=5,
                quantitative_rigor=5,
                causal_logic=5,
                risk_completeness=5,
                actionability=5,
                format_compliance=5,
                overall_score=50.0,
                strengths=[],  # Empty list should fail
                weaknesses=["Test"],
                improvement_priorities=["Test"],
            )

    def test_requires_nonempty_weaknesses(self) -> None:
        """Test that weaknesses cannot be empty."""
        with pytest.raises(ValidationError):
            Critique(
                data_freshness=5,
                source_quality=5,
                quantitative_rigor=5,
                causal_logic=5,
                risk_completeness=5,
                actionability=5,
                format_compliance=5,
                overall_score=50.0,
                strengths=["Test"],
                weaknesses=[],  # Empty list should fail
                improvement_priorities=["Test"],
            )

    def test_requires_nonempty_improvement_priorities(self) -> None:
        """Test that improvement_priorities cannot be empty."""
        with pytest.raises(ValidationError):
            Critique(
                data_freshness=5,
                source_quality=5,
                quantitative_rigor=5,
                causal_logic=5,
                risk_completeness=5,
                actionability=5,
                format_compliance=5,
                overall_score=50.0,
                strengths=["Test"],
                weaknesses=["Test"],
                improvement_priorities=[],  # Empty list should fail
            )


class TestGuardianVerdict:
    """Tests for GuardianVerdict model."""

    def test_approve_with_empty_violations(self, sample_guardian_approve: GuardianVerdict) -> None:
        """Test that APPROVE verdict can have empty violations."""
        assert sample_guardian_approve.verdict == "APPROVE"
        assert sample_guardian_approve.violations == []

    def test_approve_clears_violations(self) -> None:
        """Test that APPROVE verdict automatically clears violations."""
        verdict = GuardianVerdict(
            verdict="APPROVE",
            violations=["Some violation"],  # Should be cleared
            rationale="Test rationale",
        )
        assert verdict.verdict == "APPROVE"
        assert verdict.violations == []

    def test_reject_requires_nonempty_violations(self) -> None:
        """Test that REJECT verdict requires non-empty violations."""
        with pytest.raises(ValidationError, match="REJECT verdict requires at least one violation"):
            GuardianVerdict(
                verdict="REJECT",
                violations=[],  # Empty violations for REJECT should fail
                rationale="Test rationale",
            )

    def test_reject_with_violations(self, sample_guardian_reject: GuardianVerdict) -> None:
        """Test that REJECT with violations is valid."""
        assert sample_guardian_reject.verdict == "REJECT"
        assert len(sample_guardian_reject.violations) > 0
        assert sample_guardian_reject.rationale

    def test_invalid_verdict(self) -> None:
        """Test that invalid verdict values are rejected."""
        with pytest.raises(ValidationError):
            GuardianVerdict(
                verdict="INVALID",  # type: ignore
                violations=[],
                rationale="Test",
            )


class TestABResult:
    """Tests for ABResult model."""

    def test_ab_result_creation(self, sample_ab_result: ABResult) -> None:
        """Test that ABResult can be created with valid data."""
        assert sample_ab_result.winner in ("current", "new")
        assert 0 <= sample_ab_result.current_score <= 100
        assert 0 <= sample_ab_result.new_score <= 100
        expected_margin = sample_ab_result.new_score - sample_ab_result.current_score
        assert sample_ab_result.margin == expected_margin
        assert sample_ab_result.dimension_scores
        assert sample_ab_result.reasoning
        assert sample_ab_result.position_a_was in ("current", "new")

    def test_ab_result_invalid_winner(self) -> None:
        """Test that invalid winner is rejected."""
        with pytest.raises(ValidationError):
            ABResult(
                winner="invalid",  # type: ignore
                current_score=50.0,
                new_score=60.0,
                margin=10.0,
                dimension_scores={},
                reasoning="Test",
                position_a_was="current",
            )

    def test_ab_result_score_range_validation(self) -> None:
        """Test that scores outside [0, 100] are rejected."""
        with pytest.raises(ValidationError):
            ABResult(
                winner="new",
                current_score=150.0,  # Invalid score
                new_score=60.0,
                margin=10.0,
                dimension_scores={},
                reasoning="Test",
                position_a_was="current",
            )


class TestFailureRecord:
    """Tests for FailureRecord model."""

    def test_failure_record_creation(self, sample_failure_record: FailureRecord) -> None:
        """Test that FailureRecord can be created with valid data."""
        assert sample_failure_record.change_description
        assert sample_failure_record.failure_reason in (
            "guardian_reject",
            "ab_loss",
            "human_reject",
            "near_miss",
            "duplicate",
        )
        assert sample_failure_record.iteration >= 0
        assert isinstance(sample_failure_record.created_at, datetime)

    def test_failure_record_invalid_reason(self) -> None:
        """Test that invalid failure_reason is rejected."""
        with pytest.raises(ValidationError):
            FailureRecord(
                change_description="Test",
                failure_reason="invalid_reason",  # type: ignore
                iteration=1,
            )

    def test_failure_record_negative_iteration(self) -> None:
        """Test that negative iteration is rejected."""
        with pytest.raises(ValidationError):
            FailureRecord(
                change_description="Test",
                failure_reason="guardian_reject",
                iteration=-1,  # Negative iteration should fail
            )


class TestPromptVersion:
    """Tests for PromptVersion model."""

    def test_char_count_auto_compute(self) -> None:
        """Test that char_count is auto-computed from prompt_text."""
        prompt_text = "This is a test prompt with 37 characters"
        version = PromptVersion(
            version=1,
            prompt_text=prompt_text,
            # char_count omitted - should be auto-computed
        )
        assert version.char_count == len(prompt_text)

    def test_char_count_manual_override(self) -> None:
        """Test that char_count can be manually provided."""
        version = PromptVersion(
            version=1,
            prompt_text="Short text",
            char_count=100,  # Manual value
        )
        assert version.char_count == 100

    def test_prompt_version_defaults(self) -> None:
        """Test default values for optional fields."""
        version = PromptVersion(
            version=1,
            prompt_text="Test prompt",
            char_count=11,
        )
        assert version.id is None
        assert version.change_log is None
        assert version.parent_version is None
        assert version.overall_score is None
        assert version.is_champion is False
        assert version.created_at is None

    def test_empty_prompt_text_rejected(self) -> None:
        """Test that empty prompt_text is rejected."""
        with pytest.raises(ValidationError):
            PromptVersion(
                version=1,
                prompt_text="",  # Empty text should fail
                char_count=0,
            )

    def test_negative_version_rejected(self) -> None:
        """Test that negative version numbers are rejected (version 0 allowed for seed)."""
        with pytest.raises(ValidationError):
            PromptVersion(
                version=-1,  # Negative versions are invalid; 0 is allowed for seed
                prompt_text="Test",
                char_count=4,
            )

    def test_invalid_score_rejected(self) -> None:
        """Test that scores outside [0, 100] are rejected."""
        with pytest.raises(ValidationError):
            PromptVersion(
                version=1,
                prompt_text="Test",
                char_count=4,
                overall_score=150.0,  # Invalid score
            )


class TestGraphState:
    """Tests for GraphState model."""

    def test_graph_state_defaults(self, sample_graph_state: GraphState) -> None:
        """Test that GraphState has correct default values."""
        assert sample_graph_state.stock_name == "AAPL"
        assert sample_graph_state.current_prompt
        assert sample_graph_state.current_analysis == ""
        assert sample_graph_state.current_critique is None
        assert sample_graph_state.optimized_prompt is None
        assert sample_graph_state.guardian_verdict is None
        assert sample_graph_state.ab_result is None
        assert sample_graph_state.champion_version == 1
        assert sample_graph_state.iteration == 0
        assert sample_graph_state.max_iterations == 5
        assert sample_graph_state.target_score == 85.0
        assert sample_graph_state.best_score == 0.0
        assert sample_graph_state.best_prompt == ""
        assert sample_graph_state.failure_history == []
        assert sample_graph_state.consecutive_guardian_rejects == 0
        assert sample_graph_state.total_cost_usd == 0.0
        assert sample_graph_state.messages == []

    def test_graph_state_json_serialization(self, sample_graph_state: GraphState) -> None:
        """Test that GraphState can be serialized to JSON and deserialized."""
        # Serialize to JSON
        json_str = sample_graph_state.model_dump_json()
        assert json_str

        # Deserialize from JSON
        data = json.loads(json_str)
        restored_state = GraphState(**data)

        assert restored_state.stock_name == sample_graph_state.stock_name
        assert restored_state.current_prompt == sample_graph_state.current_prompt
        assert restored_state.iteration == sample_graph_state.iteration

    def test_graph_state_with_nested_models(self) -> None:
        """Test GraphState with nested Critique and GuardianVerdict."""
        critique = Critique(
            data_freshness=8,
            source_quality=7,
            quantitative_rigor=8,
            causal_logic=7,
            risk_completeness=8,
            actionability=7,
            format_compliance=8,
            overall_score=75.0,
            strengths=["Good analysis"],
            weaknesses=["Minor gaps"],
            improvement_priorities=["Add more detail"],
        )

        verdict = GuardianVerdict(
            verdict="APPROVE",
            violations=[],
            rationale="Safe to deploy",
        )

        state = GraphState(
            stock_name="GOOGL",
            current_prompt="Analyze Google stock...",
            current_critique=critique,
            guardian_verdict=verdict,
        )

        assert state.current_critique is not None
        assert state.current_critique.overall_score == 75.0
        assert state.guardian_verdict is not None
        assert state.guardian_verdict.verdict == "APPROVE"

    def test_graph_state_empty_stock_name_rejected(self) -> None:
        """Test that empty stock_name is rejected by validation."""
        with pytest.raises(ValidationError):
            GraphState(
                stock_name="",  # Empty should fail
                current_prompt="Test prompt",
            )

    def test_graph_state_negative_target_score_rejected(self) -> None:
        """Test that negative target_score is rejected."""
        with pytest.raises(ValidationError):
            GraphState(
                stock_name="AAPL",
                current_prompt="Test",
                target_score=-10.0,  # Invalid score
            )

    def test_graph_state_target_score_over_100_rejected(self) -> None:
        """Test that target_score over 100 is rejected."""
        with pytest.raises(ValidationError):
            GraphState(
                stock_name="AAPL",
                current_prompt="Test",
                target_score=150.0,  # Invalid score
            )
