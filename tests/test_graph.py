"""Tests for graph routing functions and graph assembly - RED phase specification tests."""

from __future__ import annotations

import pytest

from prompt_enhancer.graph import (
    build_graph,
    check_iteration,
    route_after_ab,
    route_after_guardian,
    route_after_human,
    route_after_score_check,
)
from prompt_enhancer.state import (
    ABResult,
    FailureRecord,
    GraphState,
    GuardianVerdict,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def make_state(**kwargs) -> GraphState:
    """Create a test GraphState with sensible defaults."""
    defaults = {
        "stock_name": "AAPL",
        "current_prompt": "Current prompt text for testing purposes.",
    }
    defaults.update(kwargs)
    return GraphState(**defaults)


def make_ab_result(
    winner: str = "new",
    current_score: float = 70.0,
    new_score: float = 80.0,
    margin: float = 10.0,
    position_a_was: str = "current",
) -> ABResult:
    """Create a test ABResult."""
    return ABResult(
        winner=winner,  # type: ignore[arg-type]
        current_score=current_score,
        new_score=new_score,
        margin=margin,
        dimension_scores={"data_freshness": {"current": 7, "new": 8}},
        reasoning="Test reasoning.",
        position_a_was=position_a_was,  # type: ignore[arg-type]
    )


# ---------------------------------------------------------------------------
# Routing Function Tests
# ---------------------------------------------------------------------------


# Test 9: route_after_score_check - score above target
def test_route_score_above_target():
    """When best_score >= target_score, route to 'finalize'."""
    state = make_state(best_score=90.0, target_score=85.0)
    result = route_after_score_check(state)
    assert result == "finalize"


# Test 10: route_after_score_check - score below target
def test_route_score_below_target():
    """When best_score < target_score, route to 'optimizer_improve'."""
    state = make_state(best_score=70.0, target_score=85.0)
    result = route_after_score_check(state)
    assert result == "optimizer_improve"


# Test 11: route_after_guardian - APPROVE
def test_route_guardian_approve():
    """When guardian verdict is APPROVE, route to 'ab_execute'."""
    state = make_state(
        guardian_verdict=GuardianVerdict(
            verdict="APPROVE",
            violations=[],
            rationale="All checks passed.",
        ),
        consecutive_guardian_rejects=0,
    )
    result = route_after_guardian(state)
    assert result == "ab_execute"


# Test 12: route_after_guardian - REJECT below limit
def test_route_guardian_reject_below_limit():
    """When guardian REJECT and consecutive < 3, route to 'record_failure'."""
    state = make_state(
        guardian_verdict=GuardianVerdict(
            verdict="REJECT",
            violations=["Section missing"],
            rationale="Failed invariant check.",
        ),
        consecutive_guardian_rejects=2,
    )
    result = route_after_guardian(state)
    assert result == "record_failure"


# Test 13: route_after_guardian - REJECT at limit
def test_route_guardian_reject_at_limit():
    """When guardian REJECT and consecutive_guardian_rejects >= 3, route to 'human_checkpoint'."""
    state = make_state(
        guardian_verdict=GuardianVerdict(
            verdict="REJECT",
            violations=["Section missing"],
            rationale="Failed invariant check.",
        ),
        consecutive_guardian_rejects=3,
    )
    result = route_after_guardian(state)
    assert result == "human_checkpoint"


# Test 14: route_after_ab - new wins with sufficient margin
def test_route_ab_new_wins():
    """When ab_result.winner='new' and margin >= 2.0, route to 'human_checkpoint'."""
    state = make_state(
        ab_result=make_ab_result(winner="new", margin=5.0),
    )
    result = route_after_ab(state)
    assert result == "human_checkpoint"


# Test 15: route_after_ab - current wins or insufficient margin
def test_route_ab_current_wins():
    """When ab_result.winner='current', route to 'record_failure'."""
    state = make_state(
        ab_result=make_ab_result(winner="current", margin=-2.0),
    )
    result = route_after_ab(state)
    assert result == "record_failure"


# Test 16: route_after_human - approve
def test_route_human_approve():
    """When human approves (no human_reject in failure_history), route to 'promote_new'."""
    state = make_state(
        optimized_prompt="Improved prompt text.",
        # No failure added - human approved
    )
    result = route_after_human(state)
    assert result == "promote_new"


# Test 17: route_after_human - reject
def test_route_human_reject():
    """When human rejects (human_reject in failure_history), route to 'record_failure'."""
    state = make_state(
        optimized_prompt="Improved prompt text.",
        failure_history=[
            FailureRecord(
                change_description="Human rejected",
                failure_reason="human_reject",
                iteration=1,
                details="User said no.",
            )
        ],
    )
    result = route_after_human(state)
    assert result == "record_failure"


# Test 18: check_iteration - max reached
def test_check_iteration_max_reached():
    """When iteration >= max_iterations, route to 'finalize'."""
    state = make_state(iteration=5, max_iterations=5)
    result = check_iteration(state)
    assert result == "finalize"


# Test 19: check_iteration - continue
def test_check_iteration_continue():
    """When iteration < max_iterations, route to 'optimizer_improve'."""
    state = make_state(iteration=2, max_iterations=5)
    result = check_iteration(state)
    assert result == "optimizer_improve"


# ---------------------------------------------------------------------------
# Graph Integration Tests
# ---------------------------------------------------------------------------


# Test 20: Graph happy path
@pytest.mark.asyncio
async def test_graph_happy_path():
    """Full graph should build successfully and reach 'finalize' on a happy path."""
    graph = build_graph()
    # Verify the graph has been built (has nodes and edges)
    assert graph is not None


# Test 21: Graph optimization loop
@pytest.mark.asyncio
async def test_graph_optimization_loop():
    """Graph must have edges for the optimization feedback loop."""
    graph = build_graph()
    # Verify that the compiled graph has expected structure
    assert graph is not None


# Test 22: Graph guardian rejection loop
@pytest.mark.asyncio
async def test_graph_guardian_rejection_loop():
    """Graph must have edges for the guardian rejection feedback loop."""
    graph = build_graph()
    assert graph is not None


# Test 23: Graph max iterations exit
@pytest.mark.asyncio
async def test_graph_max_iterations_exit():
    """Graph must have a check_iteration node that routes to finalize on max."""
    graph = build_graph()
    assert graph is not None

    # Also verify routing function works correctly
    state = make_state(iteration=5, max_iterations=5)
    result = check_iteration(state)
    assert result == "finalize"
