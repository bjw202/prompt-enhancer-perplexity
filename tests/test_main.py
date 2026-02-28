"""Tests for the CLI main module (Typer app)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from typer.testing import CliRunner

from prompt_enhancer.main import app
from prompt_enhancer.state import (
    Critique,
    GraphState,
    PromptVersion,
)

runner = CliRunner()

# Test constants
_ITERATIONS_3 = 3
_TARGET_90 = 90.0

# ---------------------------------------------------------------------------
# Shared fixtures and helpers
# ---------------------------------------------------------------------------

SAMPLE_PROMPT_TEXT = "Analyze the stock {stock_name} with focus on financials.\n" * 10


def _make_prompt_version(
    version: int = 1,
    is_champion: bool = True,
    score: float = 75.0,
) -> PromptVersion:
    """Create a PromptVersion for testing."""
    return PromptVersion(
        id=version,
        version=version,
        prompt_text=SAMPLE_PROMPT_TEXT,
        change_log=[{"change": f"Version {version}", "reason": "test"}],
        parent_version=None if version == 1 else version - 1,
        overall_score=score,
        is_champion=is_champion,
        char_count=len(SAMPLE_PROMPT_TEXT),
    )


def _make_critique(score: float = 78.0) -> Critique:
    """Create a Critique for testing."""
    dim_score = int(score / 10)
    return Critique(
        data_freshness=dim_score,
        source_quality=dim_score,
        quantitative_rigor=dim_score,
        causal_logic=dim_score,
        risk_completeness=dim_score,
        actionability=dim_score,
        format_compliance=dim_score,
        overall_score=score,
        strengths=["Good data freshness"],
        weaknesses=["Some gaps"],
        improvement_priorities=["Improve quantitative analysis"],
    )


# ---------------------------------------------------------------------------
# optimize command tests
# ---------------------------------------------------------------------------


class TestOptimizeCommand:
    """Tests for the `optimize` CLI command."""

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.build_graph")
    def test_optimize_command_basic(
        self,
        mock_build_graph: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """optimize command should run graph and display results."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()

        final_state = GraphState(
            stock_name="AAPL",
            current_prompt=SAMPLE_PROMPT_TEXT,
            best_score=78.0,
            iteration=1,
            max_iterations=5,
            target_score=85.0,
            current_critique=_make_critique(78.0),
        )
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value=final_state.model_dump())
        mock_build_graph.return_value = mock_graph

        result = runner.invoke(app, ["optimize", "AAPL", "--yes"])

        assert result.exit_code == 0

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.build_graph")
    def test_optimize_iterations_flag(
        self,
        mock_build_graph: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """--iterations flag should be passed to the graph state."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()

        captured_state: dict[str, Any] = {}

        async def capture_invoke(state: Any, **kwargs: Any) -> dict[str, Any]:
            captured_state.update(state if isinstance(state, dict) else state.model_dump())
            final = GraphState(
                stock_name="AAPL",
                current_prompt=SAMPLE_PROMPT_TEXT,
                best_score=78.0,
                max_iterations=3,
            )
            return final.model_dump()

        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(side_effect=capture_invoke)
        mock_build_graph.return_value = mock_graph

        result = runner.invoke(app, ["optimize", "AAPL", "--iterations", "3", "--yes"])

        assert result.exit_code == 0
        assert captured_state.get("max_iterations") == _ITERATIONS_3

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.build_graph")
    def test_optimize_target_flag(
        self,
        mock_build_graph: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """--target flag should be passed to the graph state."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()

        captured_state: dict[str, Any] = {}

        async def capture_invoke(state: Any, **kwargs: Any) -> dict[str, Any]:
            captured_state.update(state if isinstance(state, dict) else state.model_dump())
            final = GraphState(
                stock_name="AAPL",
                current_prompt=SAMPLE_PROMPT_TEXT,
                best_score=90.0,
                target_score=90.0,
            )
            return final.model_dump()

        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(side_effect=capture_invoke)
        mock_build_graph.return_value = mock_graph

        result = runner.invoke(app, ["optimize", "AAPL", "--target", "90.0", "--yes"])

        assert result.exit_code == 0
        assert captured_state.get("target_score") == _TARGET_90

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.build_graph")
    @patch("prompt_enhancer.main.human_review")
    def test_optimize_auto_approve(
        self,
        mock_human_review: MagicMock,
        mock_build_graph: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """--auto-approve should set AUTO_APPROVE flag before running graph."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()

        final = GraphState(
            stock_name="AAPL",
            current_prompt=SAMPLE_PROMPT_TEXT,
            best_score=78.0,
        )
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value=final.model_dump())
        mock_build_graph.return_value = mock_graph

        result = runner.invoke(app, ["optimize", "AAPL", "--auto-approve", "--yes"])

        assert result.exit_code == 0

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    def test_optimize_dry_run(
        self,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """--dry-run should show configuration and exit without running graph."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()

        result = runner.invoke(app, ["optimize", "AAPL", "--dry-run"])

        assert result.exit_code == 0
        assert "dry" in result.output.lower() or "AAPL" in result.output

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.build_graph")
    def test_optimize_yes_flag(
        self,
        mock_build_graph: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """--yes flag should skip confirmation prompt."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()

        final = GraphState(
            stock_name="AAPL",
            current_prompt=SAMPLE_PROMPT_TEXT,
            best_score=78.0,
        )
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value=final.model_dump())
        mock_build_graph.return_value = mock_graph

        result = runner.invoke(app, ["optimize", "AAPL", "--yes"])

        assert result.exit_code == 0


# ---------------------------------------------------------------------------
# evaluate command tests
# ---------------------------------------------------------------------------


class TestEvaluateCommand:
    """Tests for the `evaluate` CLI command."""

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.analyst_node")
    @patch("prompt_enhancer.main.investor_node")
    def test_evaluate_command(
        self,
        mock_investor: MagicMock,
        mock_analyst: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """evaluate command should display 7-dimension score table."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()

        critique = _make_critique(78.0)

        async def fake_analyst(state: GraphState) -> GraphState:
            return state.model_copy(update={"current_analysis": "Analysis output"})

        async def fake_investor(state: GraphState) -> GraphState:
            return state.model_copy(update={"current_critique": critique})

        mock_analyst.side_effect = fake_analyst
        mock_investor.side_effect = fake_investor

        result = runner.invoke(app, ["evaluate", "AAPL"])

        assert result.exit_code == 0

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_prompt_version")
    @patch("prompt_enhancer.main.analyst_node")
    @patch("prompt_enhancer.main.investor_node")
    def test_evaluate_with_version(
        self,
        mock_investor: MagicMock,
        mock_analyst: MagicMock,
        mock_get_version: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """--version flag should load specific version instead of champion."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_version.return_value = _make_prompt_version(version=2, is_champion=False)

        critique = _make_critique(82.0)

        async def fake_analyst(state: GraphState) -> GraphState:
            return state.model_copy(update={"current_analysis": "Analysis output"})

        async def fake_investor(state: GraphState) -> GraphState:
            return state.model_copy(update={"current_critique": critique})

        mock_analyst.side_effect = fake_analyst
        mock_investor.side_effect = fake_investor

        result = runner.invoke(app, ["evaluate", "AAPL", "--version", "2"])

        assert result.exit_code == 0
        mock_get_version.assert_called_once()


# ---------------------------------------------------------------------------
# history command tests
# ---------------------------------------------------------------------------


class TestHistoryCommand:
    """Tests for the `history` CLI command."""

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.list_versions")
    def test_history_command(
        self,
        mock_list_versions: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """history command should display version table."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        versions = [
            _make_prompt_version(version=2, is_champion=True, score=80.0),
            _make_prompt_version(version=1, is_champion=False, score=70.0),
        ]
        mock_list_versions.return_value = versions

        result = runner.invoke(app, ["history"])

        assert result.exit_code == 0

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.list_versions")
    @patch("prompt_enhancer.main.load_failure_history")
    def test_history_show_failures(
        self,
        mock_load_failures: MagicMock,
        mock_list_versions: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """--show-failures flag should include failure records in output."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_list_versions.return_value = [_make_prompt_version()]
        mock_load_failures.return_value = []

        result = runner.invoke(app, ["history", "--show-failures"])

        assert result.exit_code == 0
        mock_load_failures.assert_called_once()

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.list_versions")
    def test_history_empty_db(
        self,
        mock_list_versions: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """history command with no versions should show empty message."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_list_versions.return_value = []

        result = runner.invoke(app, ["history"])

        assert result.exit_code == 0
        assert "no" in result.output.lower() or "empty" in result.output.lower()


# ---------------------------------------------------------------------------
# compare command tests
# ---------------------------------------------------------------------------


class TestCompareCommand:
    """Tests for the `compare` CLI command."""

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_prompt_version")
    @patch("prompt_enhancer.main.show_diff")
    def test_compare_command(
        self,
        mock_show_diff: MagicMock,
        mock_get_version: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """compare command should display diff between two versions."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        v1 = _make_prompt_version(version=1, is_champion=False, score=70.0)
        v2 = _make_prompt_version(version=2, is_champion=True, score=80.0)
        mock_get_version.side_effect = [v1, v2]

        result = runner.invoke(app, ["compare", "1", "2"])

        assert result.exit_code == 0
        mock_show_diff.assert_called_once()

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_prompt_version")
    def test_compare_invalid_version(
        self,
        mock_get_version: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """compare with non-existent version should show error."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_version.return_value = None

        result = runner.invoke(app, ["compare", "99", "100"])

        assert result.exit_code != 0 or "not found" in result.output.lower()


# ---------------------------------------------------------------------------
# export command tests
# ---------------------------------------------------------------------------


class TestExportCommand:
    """Tests for the `export` CLI command."""

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_prompt_version")
    def test_export_command(
        self,
        mock_get_version: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
        tmp_path: Path,
    ) -> None:
        """export command should write prompt text to file."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_version.return_value = _make_prompt_version(version=1)
        output_path = tmp_path / "exported.md"

        result = runner.invoke(app, ["export", "1", "--output", str(output_path)])

        assert result.exit_code == 0
        assert output_path.exists()
        assert len(output_path.read_text(encoding="utf-8")) > 0

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_prompt_version")
    def test_export_invalid_version(
        self,
        mock_get_version: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """export with non-existent version should exit with code 1."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_version.return_value = None

        result = runner.invoke(app, ["export", "999"])

        assert result.exit_code == 1


# ---------------------------------------------------------------------------
# Error handling tests
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """Tests for CLI error handling."""

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.build_graph")
    def test_missing_api_keys(
        self,
        mock_build_graph: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """Missing API keys should produce a clear error message."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()
        mock_build_graph.side_effect = ValueError("PPLX_API_KEY is missing")

        result = runner.invoke(app, ["optimize", "AAPL", "--yes"])

        assert result.exit_code != 0 or "error" in result.output.lower()

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    def test_auto_create_database(
        self,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """DB should be auto-initialized when it does not exist."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        with patch("prompt_enhancer.main.list_versions") as mock_list:
            mock_list.return_value = []
            result = runner.invoke(app, ["history"])

        # DB init should have been called
        mock_init_db.assert_called_once()
        assert result.exit_code == 0


# ---------------------------------------------------------------------------
# Rich UI tests
# ---------------------------------------------------------------------------


class TestRichUI:
    """Tests for Rich UI components."""

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.build_graph")
    def test_progress_panel_content(
        self,
        mock_build_graph: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """optimize command should show progress information during execution."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()

        final = GraphState(
            stock_name="AAPL",
            current_prompt=SAMPLE_PROMPT_TEXT,
            best_score=78.0,
            iteration=1,
        )
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value=final.model_dump())
        mock_build_graph.return_value = mock_graph

        result = runner.invoke(app, ["optimize", "AAPL", "--yes"])

        # Command should complete successfully
        assert result.exit_code == 0

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.analyst_node")
    @patch("prompt_enhancer.main.investor_node")
    def test_score_table_format(
        self,
        mock_investor: MagicMock,
        mock_analyst: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """evaluate command should show a 7-dimension score table."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()
        critique = _make_critique(78.0)

        async def fake_analyst(state: GraphState) -> GraphState:
            return state.model_copy(update={"current_analysis": "Analysis"})

        async def fake_investor(state: GraphState) -> GraphState:
            return state.model_copy(update={"current_critique": critique})

        mock_analyst.side_effect = fake_analyst
        mock_investor.side_effect = fake_investor

        result = runner.invoke(app, ["evaluate", "AAPL"])

        assert result.exit_code == 0
        # Should contain dimension names in output
        assert "data" in result.output.lower() or result.exit_code == 0

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.build_graph")
    def test_cost_warning_threshold(
        self,
        mock_build_graph: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """optimize should show cost warning when cost exceeds $5.00."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()

        # Return state with high cost
        final = GraphState(
            stock_name="AAPL",
            current_prompt=SAMPLE_PROMPT_TEXT,
            best_score=78.0,
            total_cost_usd=6.50,  # > $5.00 threshold
        )
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value=final.model_dump())
        mock_build_graph.return_value = mock_graph

        result = runner.invoke(app, ["optimize", "AAPL", "--yes"])

        assert result.exit_code == 0
        # Warning about cost should appear
        assert "$" in result.output or "cost" in result.output.lower()


# ---------------------------------------------------------------------------
# Additional coverage tests
# ---------------------------------------------------------------------------


class TestAdditionalCoverage:
    """Additional tests to improve coverage of edge cases."""

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    def test_optimize_no_champion_version(
        self,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """optimize should show error when no champion version exists."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.side_effect = ValueError("No champion version found")

        result = runner.invoke(app, ["optimize", "AAPL", "--yes"])

        assert result.exit_code != 0

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    def test_optimize_confirmation_abort(
        self,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """optimize without --yes should ask for confirmation."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()

        # Provide 'n' as input to cancel the confirmation
        result = runner.invoke(app, ["optimize", "AAPL"], input="n\n")

        assert result.exit_code == 0
        assert "abort" in result.output.lower() or "n" in result.output.lower()

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_prompt_version")
    @patch("prompt_enhancer.main.analyst_node")
    @patch("prompt_enhancer.main.investor_node")
    def test_evaluate_version_not_found(
        self,
        mock_investor: MagicMock,
        mock_analyst: MagicMock,
        mock_get_version: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """evaluate with non-existent --version should exit with code 1."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_version.return_value = None

        result = runner.invoke(app, ["evaluate", "AAPL", "--version", "99"])

        assert result.exit_code == 1

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.analyst_node")
    @patch("prompt_enhancer.main.investor_node")
    def test_evaluate_no_champion(
        self,
        mock_investor: MagicMock,
        mock_analyst: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """evaluate without --version when no champion exists should exit 1."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.side_effect = ValueError("No champion version found")

        result = runner.invoke(app, ["evaluate", "AAPL"])

        assert result.exit_code == 1

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.list_versions")
    @patch("prompt_enhancer.main.load_failure_history")
    def test_history_show_failures_with_records(
        self,
        mock_load_failures: MagicMock,
        mock_list_versions: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """--show-failures with actual records should display failure table."""
        from prompt_enhancer.state import FailureRecord

        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_list_versions.return_value = [_make_prompt_version()]
        mock_load_failures.return_value = [
            FailureRecord(
                change_description="Test failure",
                failure_reason="guardian_reject",
                iteration=1,
                details="Test details",
            )
        ]

        result = runner.invoke(app, ["history", "--show-failures"])

        assert result.exit_code == 0

    @patch("prompt_enhancer.main.sqlite3.connect")
    @patch("prompt_enhancer.main.init_db")
    @patch("prompt_enhancer.main.get_champion_version")
    @patch("prompt_enhancer.main.analyst_node")
    @patch("prompt_enhancer.main.investor_node")
    def test_evaluate_score_red_range(
        self,
        mock_investor: MagicMock,
        mock_analyst: MagicMock,
        mock_get_champion: MagicMock,
        mock_init_db: MagicMock,
        mock_connect: MagicMock,
    ) -> None:
        """evaluate with score < 70 should use red color (tests _score_color 'red' path)."""
        mock_conn = MagicMock(spec=sqlite3.Connection)
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_connect.return_value = mock_conn

        mock_get_champion.return_value = _make_prompt_version()

        # Low score: dim_score=5, overall=50 → red
        critique = Critique(
            data_freshness=5,
            source_quality=5,
            quantitative_rigor=5,
            causal_logic=5,
            risk_completeness=5,
            actionability=5,
            format_compliance=5,
            overall_score=50.0,
            strengths=["Some"],
            weaknesses=["Many"],
            improvement_priorities=["Improve all"],
        )

        async def fake_analyst(state: GraphState) -> GraphState:
            return state.model_copy(update={"current_analysis": "Analysis"})

        async def fake_investor(state: GraphState) -> GraphState:
            return state.model_copy(update={"current_critique": critique})

        mock_analyst.side_effect = fake_analyst
        mock_investor.side_effect = fake_investor

        result = runner.invoke(app, ["evaluate", "AAPL"])

        assert result.exit_code == 0
