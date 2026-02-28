"""CLI entry point for the Stock Analysis Prompt Enhancer.

Commands:
    optimize  - Run full optimization loop
    evaluate  - Run single evaluation
    history   - List prompt versions
    compare   - Compare two prompt versions
    export    - Export prompt text to file
"""

from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path
from typing import Annotated, Any

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from prompt_enhancer.graph import build_graph
from prompt_enhancer.nodes import human_review as human_review_module
from prompt_enhancer.nodes.analyst import analyst_node
from prompt_enhancer.nodes.investor import investor_node
from prompt_enhancer.state import DIMENSION_WEIGHTS, GraphState
from prompt_enhancer.storage.db import init_db
from prompt_enhancer.storage.failure_store import load_failure_history
from prompt_enhancer.storage.prompt_store import (
    get_champion_version,
    get_prompt_version,
    list_versions,
    promote_version,
    save_prompt_version,
)
from prompt_enhancer.utils.diff_utils import show_diff

# Re-export for test mocking convenience
human_review = human_review_module

app = typer.Typer(
    name="prompt-enhancer",
    help="Stock Analysis Prompt Enhancer CLI",
    add_completion=False,
)


@app.callback()
def _startup() -> None:
    """Load environment variables before any command runs."""
    load_dotenv()

console = Console()

# Cost warning threshold
_COST_WARNING_THRESHOLD = 5.00

# Default DB path
_DEFAULT_DB_PATH = "data/prompt_enhancer.db"


def _get_db_connection(
    db_path: str = _DEFAULT_DB_PATH,
    prompt_path: str = "docs/prompt.md",
) -> sqlite3.Connection:
    """Open a SQLite connection and initialize the DB schema.

    Args:
        db_path: Path to the SQLite database file.
        prompt_path: Path to the seed prompt file for auto-seeding on first run.

    Returns:
        An open, initialized sqlite3.Connection.
    """
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    init_db(conn, prompt_path=Path(prompt_path))
    return conn


def _score_color(score: float) -> str:
    """Return Rich color string based on score value.

    Args:
        score: Score value [0-100].

    Returns:
        Rich color name string.
    """
    if score >= 85.0:  # noqa: PLR2004
        return "green"
    if score >= 70.0:  # noqa: PLR2004
        return "yellow"
    return "red"


def _print_score_table(state: GraphState) -> None:
    """Print a Rich table showing 7-dimension scores from critique.

    Args:
        state: GraphState with current_critique populated.
    """
    critique = state.current_critique
    if critique is None:
        console.print("[yellow]No critique data available.[/yellow]")
        return

    table = Table(
        title="Evaluation Score Breakdown",
        show_header=True,
        header_style="bold blue",
    )
    table.add_column("Dimension", style="bold")
    table.add_column("Score", justify="right")
    table.add_column("Weight", justify="right")
    table.add_column("Weighted", justify="right")

    for dim, weight in DIMENSION_WEIGHTS.items():
        dim_score: int = getattr(critique, dim)
        weighted = dim_score * weight * 10
        color = _score_color(dim_score * 10)
        table.add_row(
            dim.replace("_", " ").title(),
            f"[{color}]{dim_score}[/{color}]",
            f"{weight:.0%}",
            f"[{color}]{weighted:.1f}[/{color}]",
        )

    overall_color = _score_color(critique.overall_score)
    table.add_section()
    table.add_row(
        "[bold]Overall Score[/bold]",
        "",
        "",
        f"[bold {overall_color}]{critique.overall_score:.1f}[/bold {overall_color}]",
    )

    console.print(table)


def _build_graph_lazy() -> Any:
    """Build the LangGraph for prompt optimization.

    Returns:
        Compiled LangGraph ready for invocation.
    """
    return build_graph()


# ---------------------------------------------------------------------------
# optimize command
# ---------------------------------------------------------------------------


@app.command()
def optimize(
    stock_name: Annotated[str, typer.Argument(help="Stock name for analysis")],
    iterations: Annotated[int, typer.Option("--iterations", "-n", help="Max iterations")] = 5,
    target: Annotated[float, typer.Option("--target", "-t", help="Target score")] = 85.0,
    auto_approve: Annotated[
        bool, typer.Option("--auto-approve", help="Skip human review")
    ] = False,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Skip confirmation")] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Show config, do not run")] = False,
    db_path: Annotated[
        str, typer.Option("--db-path", help="Database path")
    ] = _DEFAULT_DB_PATH,
) -> None:
    """Run full optimization loop for STOCK_NAME."""
    if dry_run:
        console.print(
            Panel(
                f"[bold]Dry Run Configuration[/bold]\n"
                f"Stock: {stock_name}\n"
                f"Iterations: {iterations}\n"
                f"Target Score: {target}\n"
                f"Auto-Approve: {auto_approve}\n"
                f"DB Path: {db_path}",
                title="[yellow]Dry Run[/yellow]",
                border_style="yellow",
            )
        )
        return

    if not yes:
        confirmed = typer.confirm(
            f"Run optimization for '{stock_name}' (up to {iterations} iterations)?"
        )
        if not confirmed:
            console.print("[yellow]Aborted.[/yellow]")
            raise typer.Exit(0)

    # Set auto-approve mode if requested
    if auto_approve:
        human_review_module.AUTO_APPROVE = True

    conn = _get_db_connection(db_path)
    try:
        try:
            champion = get_champion_version(conn)
            current_prompt = champion.prompt_text
        except ValueError as exc:
            console.print(f"[red]Error: {exc}[/red]")
            console.print("[yellow]Hint: Run `history` to check DB status.[/yellow]")
            raise typer.Exit(1) from exc

        console.print(
            Panel(
                f"[bold]Starting optimization for: {stock_name}[/bold]\n"
                f"Champion version: v{champion.version}\n"
                f"Target score: {target}\n"
                f"Max iterations: {iterations}",
                title="Optimize",
                border_style="blue",
            )
        )

        initial_state = GraphState(
            stock_name=stock_name,
            current_prompt=current_prompt,
            max_iterations=iterations,
            target_score=target,
        )

        try:
            graph = _build_graph_lazy()
        except Exception as exc:
            console.print(f"[red]Error building graph: {exc}[/red]")
            raise typer.Exit(1) from exc

        async def _run() -> GraphState:
            result: Any = await graph.ainvoke(initial_state.model_dump())
            if isinstance(result, dict):
                return GraphState(**result)
            return GraphState(**result)

        with console.status("[bold green]Running optimization...[/bold green]"):
            final_state = asyncio.run(_run())

        # Show results
        console.print(
            Panel(
                f"[bold]Optimization Complete[/bold]\n"
                f"Best Score: [{_score_color(final_state.best_score)}]"
                f"{final_state.best_score:.1f}[/{_score_color(final_state.best_score)}]\n"
                f"Iterations: {final_state.iteration}/{iterations}\n"
                f"Cost: ${final_state.total_cost_usd:.4f}",
                title="[green]Results[/green]",
                border_style="green",
            )
        )

        if final_state.total_cost_usd > _COST_WARNING_THRESHOLD:
            console.print(
                f"[yellow]Cost warning: ${final_state.total_cost_usd:.4f} "
                f"exceeds ${_COST_WARNING_THRESHOLD:.2f} threshold[/yellow]"
            )

        if final_state.current_critique:
            _print_score_table(final_state)

        # Persist promoted champion to DB if prompt was improved
        if final_state.current_prompt != current_prompt:
            new_version = champion.version + 1
            save_prompt_version(
                conn,
                version=new_version,
                prompt_text=final_state.current_prompt,
                change_log=[{
                    "change": f"{stock_name} AI 최적화",
                    "reason": (
                        f"최고 점수: {final_state.best_score:.1f}"
                        f" ({final_state.iteration}회 반복)"
                    ),
                }],
                parent_version=champion.id,
                score=final_state.best_score if final_state.best_score > 0 else None,
            )
            promote_version(conn, new_version)
            console.print(
                Panel(
                    f"[bold]새 챔피언 프롬프트 저장됨[/bold]\n"
                    f"버전: v{new_version}\n"
                    f"최고 점수: {final_state.best_score:.1f}\n"
                    f"이전 버전: v{champion.version}",
                    title="[green]챔피언 업데이트[/green]",
                    border_style="green",
                )
            )

    finally:
        conn.close()
        # Reset auto-approve
        if auto_approve:
            human_review_module.AUTO_APPROVE = False


# ---------------------------------------------------------------------------
# evaluate command
# ---------------------------------------------------------------------------


@app.command()
def evaluate(
    stock_name: Annotated[str, typer.Argument(help="Stock name for evaluation")],
    version: Annotated[
        int | None, typer.Option("--version", "-v", help="Version to evaluate")
    ] = None,
    db_path: Annotated[
        str, typer.Option("--db-path", help="Database path")
    ] = _DEFAULT_DB_PATH,
) -> None:
    """Run single evaluation for STOCK_NAME."""
    conn = _get_db_connection(db_path)
    try:
        if version is not None:
            pv = get_prompt_version(conn, version)
            if pv is None:
                console.print(f"[red]Version {version} not found.[/red]")
                raise typer.Exit(1)
            prompt_text = pv.prompt_text
        else:
            try:
                champion = get_champion_version(conn)
                prompt_text = champion.prompt_text
            except ValueError as exc:
                console.print(f"[red]Error: {exc}[/red]")
                raise typer.Exit(1) from exc

        console.print(f"[bold]Evaluating '{stock_name}'...[/bold]")

        state = GraphState(
            stock_name=stock_name,
            current_prompt=prompt_text,
        )

        async def _run() -> GraphState:
            state_after_analyst = await analyst_node(state)
            state_after_investor = await investor_node(state_after_analyst)
            return state_after_investor

        with console.status("[bold green]Running evaluation...[/bold green]"):
            final_state = asyncio.run(_run())

        _print_score_table(final_state)

    finally:
        conn.close()


# ---------------------------------------------------------------------------
# history command
# ---------------------------------------------------------------------------


@app.command()
def history(
    limit: Annotated[
        int | None, typer.Option("--limit", "-n", help="Max versions to show")
    ] = None,
    show_failures: Annotated[
        bool, typer.Option("--show-failures", help="Include failure records")
    ] = False,
    db_path: Annotated[
        str, typer.Option("--db-path", help="Database path")
    ] = _DEFAULT_DB_PATH,
) -> None:
    """List prompt versions."""
    conn = _get_db_connection(db_path)
    try:
        versions = list_versions(conn, limit=limit)

        if not versions:
            console.print("[yellow]No prompt versions found.[/yellow]")
            return

        table = Table(
            title="Prompt Version History",
            show_header=True,
            header_style="bold blue",
        )
        table.add_column("Version", justify="right")
        table.add_column("Score", justify="right")
        table.add_column("Champion", justify="center")
        table.add_column("Chars", justify="right")
        table.add_column("Created At")
        table.add_column("Change Summary")

        for pv in versions:
            score_str = (
                f"[{_score_color(pv.overall_score)}]{pv.overall_score:.1f}"
                f"[/{_score_color(pv.overall_score)}]"
                if pv.overall_score is not None
                else "-"
            )
            champion_str = "[bold green]✓[/bold green]" if pv.is_champion else ""
            created_str = (
                pv.created_at.strftime("%Y-%m-%d %H:%M")
                if pv.created_at
                else "-"
            )
            change_summary = ""
            if pv.change_log:
                first_change = pv.change_log[0]
                change_summary = str(first_change.get("change", ""))[:50]

            table.add_row(
                f"v{pv.version}",
                score_str,
                champion_str,
                str(pv.char_count),
                created_str,
                change_summary,
            )

        console.print(table)

        if show_failures:
            failures = load_failure_history(conn)
            if failures:
                fail_table = Table(
                    title="Failure History",
                    show_header=True,
                    header_style="bold red",
                )
                fail_table.add_column("Iteration", justify="right")
                fail_table.add_column("Reason")
                fail_table.add_column("Description")

                for fr in failures:
                    fail_table.add_row(
                        str(fr.iteration),
                        fr.failure_reason,
                        fr.change_description[:60],
                    )
                console.print(fail_table)
            else:
                console.print("[green]No failure records.[/green]")

    finally:
        conn.close()


# ---------------------------------------------------------------------------
# compare command
# ---------------------------------------------------------------------------


@app.command()
def compare(
    v1: Annotated[int, typer.Argument(help="First version number")],
    v2: Annotated[int, typer.Argument(help="Second version number")],
    db_path: Annotated[
        str, typer.Option("--db-path", help="Database path")
    ] = _DEFAULT_DB_PATH,
) -> None:
    """Compare two prompt versions V1 and V2."""
    conn = _get_db_connection(db_path)
    try:
        pv1 = get_prompt_version(conn, v1)
        if pv1 is None:
            console.print(f"[red]Version {v1} not found.[/red]")
            raise typer.Exit(1)

        pv2 = get_prompt_version(conn, v2)
        if pv2 is None:
            console.print(f"[red]Version {v2} not found.[/red]")
            raise typer.Exit(1)

        console.print(f"[bold]Comparing v{v1} → v{v2}[/bold]")

        score1_str = f"{pv1.overall_score:.1f}" if pv1.overall_score is not None else "N/A"
        score2_str = f"{pv2.overall_score:.1f}" if pv2.overall_score is not None else "N/A"
        console.print(f"v{v1} score: {score1_str}  →  v{v2} score: {score2_str}")

        show_diff(pv1.prompt_text, pv2.prompt_text)

    finally:
        conn.close()


# ---------------------------------------------------------------------------
# export command
# ---------------------------------------------------------------------------


@app.command()
def export(
    version: Annotated[int, typer.Argument(help="Version number to export")],
    output: Annotated[
        str | None, typer.Option("--output", "-o", help="Output file path")
    ] = None,
    db_path: Annotated[
        str, typer.Option("--db-path", help="Database path")
    ] = _DEFAULT_DB_PATH,
) -> None:
    """Export prompt text for VERSION to a file."""
    conn = _get_db_connection(db_path)
    try:
        pv = get_prompt_version(conn, version)
        if pv is None:
            console.print(f"[red]Version {version} not found.[/red]")
            raise typer.Exit(1)

        output_path = Path(output) if output else Path(f"prompt_v{version}.md")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(pv.prompt_text, encoding="utf-8")

        line_count = pv.prompt_text.count("\n") + 1
        console.print(
            f"[green]Exported v{version} to {output_path} "
            f"({line_count} lines)[/green]"
        )

    finally:
        conn.close()


if __name__ == "__main__":
    app()
