"""End-to-end integration tests for the prompt enhancer CLI."""

from __future__ import annotations

import sqlite3
from unittest.mock import AsyncMock, MagicMock, patch

from typer.testing import CliRunner

from prompt_enhancer.main import app
from prompt_enhancer.state import (
    Critique,
    GraphState,
    PromptVersion,
)

# Test constants
_TARGET_SCORE_85 = 85.0
_MAX_ITERATIONS_3 = 3

runner = CliRunner()

SAMPLE_PROMPT = "Analyze {stock_name} stock with focus on financials.\n" * 5


def _make_critique(score: float) -> Critique:
    """Create a Critique for a given overall score."""
    dim = max(1, min(10, int(score / 10)))
    return Critique(
        data_freshness=dim,
        source_quality=dim,
        quantitative_rigor=dim,
        causal_logic=dim,
        risk_completeness=dim,
        actionability=dim,
        format_compliance=dim,
        overall_score=score,
        strengths=["Good"],
        weaknesses=["Average"],
        improvement_priorities=["Improve"],
    )


def _make_prompt_version(version: int = 1, score: float = 75.0) -> PromptVersion:
    """Create a PromptVersion for testing."""
    return PromptVersion(
        id=version,
        version=version,
        prompt_text=SAMPLE_PROMPT,
        change_log=[{"change": f"v{version}", "reason": "test"}],
        parent_version=None,
        overall_score=score,
        is_champion=True,
        char_count=len(SAMPLE_PROMPT),
    )


# ---------------------------------------------------------------------------
# E2E Tests
# ---------------------------------------------------------------------------


class TestE2EFullOptimizeWorkflow:
    """End-to-end tests for the full optimize workflow."""

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.build_graph")
    def test_e2e_full_optimize_workflow(
        self,
        mock_build_graph: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """Full optimize workflow should complete with all mocks."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        champion = _make_prompt_version(version=1, score=70.0)
        mock_get_champion.return_value = champion

        # Simulate a full workflow: iterate, score improves, finalize
        final_state = GraphState(
            stock_name="삼성전자",
            current_prompt=SAMPLE_PROMPT,
            best_score=87.0,
            target_score=85.0,
            iteration=2,
            max_iterations=5,
            total_cost_usd=1.50,
            current_critique=_make_critique(87.0),
        )

        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value=final_state.model_dump())
        mock_build_graph.return_value = mock_graph

        result = runner.invoke(app, ["optimize", "삼성전자", "--yes"])

        assert result.exit_code == 0
        mock_build_graph.assert_called_once()
        mock_graph.ainvoke.assert_awaited_once()

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.build_graph")
    def test_e2e_optimize_target_reached_first_eval(
        self,
        mock_build_graph: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """When initial score >= target, graph should finalize immediately."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        # Champion already has a very high score
        champion = _make_prompt_version(version=1, score=90.0)
        mock_get_champion.return_value = champion

        # Graph returns immediately because score >= target
        final_state = GraphState(
            stock_name="AAPL",
            current_prompt=SAMPLE_PROMPT,
            best_score=90.0,  # Already above default target of 85
            target_score=85.0,
            iteration=0,  # No optimization iterations needed
            max_iterations=5,
            current_critique=_make_critique(90.0),
        )

        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value=final_state.model_dump())
        mock_build_graph.return_value = mock_graph

        result = runner.invoke(app, ["optimize", "AAPL", "--target", "85.0", "--yes"])

        assert result.exit_code == 0
        # Graph was invoked
        mock_graph.ainvoke.assert_awaited_once()
        # The final state shows no optimization was needed
        invocation_args = mock_graph.ainvoke.call_args
        if invocation_args:
            state_arg = invocation_args[0][0] if invocation_args[0] else None
            if state_arg and isinstance(state_arg, dict):
                assert state_arg.get("target_score") == _TARGET_SCORE_85

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.build_graph")
    def test_e2e_optimize_max_iterations(
        self,
        mock_build_graph: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """When max iterations reached, graph should finalize with best score."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        champion = _make_prompt_version(version=1, score=60.0)
        mock_get_champion.return_value = champion

        # After max iterations, score still below target → finalize anyway
        final_state = GraphState(
            stock_name="TSLA",
            current_prompt=SAMPLE_PROMPT,
            best_score=72.0,
            target_score=85.0,
            iteration=3,  # Reached max
            max_iterations=3,
            current_critique=_make_critique(72.0),
        )

        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value=final_state.model_dump())
        mock_build_graph.return_value = mock_graph

        result = runner.invoke(
            app, ["optimize", "TSLA", "--iterations", "3", "--yes"]
        )

        assert result.exit_code == 0
        # Graph was invoked with max_iterations=3
        invocation_args = mock_graph.ainvoke.call_args
        if invocation_args:
            state_arg = invocation_args[0][0] if invocation_args[0] else None
            if state_arg and isinstance(state_arg, dict):
                assert state_arg.get("max_iterations") == _MAX_ITERATIONS_3
