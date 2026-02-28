"""Shared fixtures for pytest tests."""

from datetime import datetime

import pytest
from pydantic import ValidationError

from prompt_enhancer.config import Settings
from prompt_enhancer.state import (
    ABResult,
    Critique,
    FailureRecord,
    GuardianVerdict,
    GraphState,
    PromptVersion,
)


@pytest.fixture
def sample_critique_all_10s() -> Critique:
    """Critique with all dimension scores at 10 (perfect score)."""
    return Critique(
        data_freshness=10,
        source_quality=10,
        quantitative_rigor=10,
        causal_logic=10,
        risk_completeness=10,
        actionability=10,
        format_compliance=10,
        overall_score=100.0,
        strengths=["Perfect data freshness", "Excellent sources"],
        weaknesses=["None identified"],
        improvement_priorities=["Maintain current standards"],
    )


@pytest.fixture
def sample_critique_all_5s() -> Critique:
    """Critique with all dimension scores at 5 (average score)."""
    return Critique(
        data_freshness=5,
        source_quality=5,
        quantitative_rigor=5,
        causal_logic=5,
        risk_completeness=5,
        actionability=5,
        format_compliance=5,
        overall_score=50.0,
        strengths=["Adequate data", "Decent analysis"],
        weaknesses=["Some gaps in reasoning"],
        improvement_priorities=["Improve quantitative analysis"],
    )


@pytest.fixture
def sample_critique_all_1s() -> Critique:
    """Critique with all dimension scores at 1 (minimum score)."""
    return Critique(
        data_freshness=1,
        source_quality=1,
        quantitative_rigor=1,
        causal_logic=1,
        risk_completeness=1,
        actionability=1,
        format_compliance=1,
        overall_score=10.0,
        strengths=["Minimal viable"],
        weaknesses=["Multiple critical issues"],
        improvement_priorities=["Complete redesign needed"],
    )


@pytest.fixture
def sample_guardian_approve() -> GuardianVerdict:
    """Guardian verdict with APPROVE decision."""
    return GuardianVerdict(
        verdict="APPROVE",
        violations=[],
        rationale="All safety checks passed. Prompt is safe to deploy.",
    )


@pytest.fixture
def sample_guardian_reject() -> GuardianVerdict:
    """Guardian verdict with REJECT decision."""
    return GuardianVerdict(
        verdict="REJECT",
        violations=["Missing safety disclaimer", "Insufficient risk warnings"],
        rationale="Prompt violates safety guidelines.",
    )


@pytest.fixture
def sample_ab_result() -> ABResult:
    """Sample A/B test result."""
    return ABResult(
        winner="new",
        current_score=65.0,
        new_score=72.0,
        margin=7.0,
        dimension_scores={
            "data_freshness": {"current": 7, "new": 8},
            "source_quality": {"current": 6, "new": 7},
        },
        reasoning="New prompt shows improvement across key dimensions.",
        position_a_was="current",
    )


@pytest.fixture
def sample_failure_record() -> FailureRecord:
    """Sample failure record."""
    return FailureRecord(
        change_description="Added risk disclaimer",
        failure_reason="guardian_reject",
        iteration=2,
        details="Guardian found the disclaimer insufficient",
        created_at=datetime.now(),
    )


@pytest.fixture
def sample_prompt_version() -> PromptVersion:
    """Sample prompt version."""
    return PromptVersion(
        id=1,
        version=1,
        prompt_text="Analyze stock XYZ with focus on...",
        change_log=[{"change": "Initial version", "reason": "Baseline"}],
        parent_version=None,
        overall_score=65.0,
        is_champion=True,
        char_count=37,
    )


@pytest.fixture
def sample_graph_state() -> GraphState:
    """Sample graph state with default values."""
    return GraphState(
        stock_name="AAPL",
        current_prompt="Analyze Apple Inc. stock performance...",
    )


@pytest.fixture
def mock_env_vars(tmp_path) -> dict:
    """Mock environment variables for testing Settings."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        """PPLX_API_KEY=pplx_test_key_123
ANTHROPIC_API_KEY=sk-ant-test-key-456
OPENAI_API_KEY=sk-openai-test-key-789
MAX_ITERATIONS=10
TARGET_SCORE=90.0
MIN_IMPROVEMENT_THRESHOLD=3.0
CONSECUTIVE_FAILURE_LIMIT=5
ANALYST_MODEL=sonar-mini
INVESTOR_MODEL=claude-3-5-sonnet-20241022
OPTIMIZER_MODEL=gpt-4o-mini
GUARDIAN_MODEL=gpt-4o-mini
AB_JUDGE_MODEL=gpt-4o-mini
DB_PATH=/tmp/test.db
PROMPT_PATH=/tmp/test_prompt.md
"""
    )
    return {"env_file": str(env_file)}
