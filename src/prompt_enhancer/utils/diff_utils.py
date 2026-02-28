"""Rich diff display utilities for the Stock Analysis Prompt Enhancer."""

from __future__ import annotations

import difflib

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text


def show_diff(old_text: str, new_text: str) -> None:
    """Display a Rich-formatted unified diff between two texts.

    Args:
        old_text: The original text content.
        new_text: The new text content.
    """
    console = Console()

    old_lines = old_text.splitlines(keepends=True)
    new_lines = new_text.splitlines(keepends=True)

    diff_lines = list(
        difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile="current",
            tofile="new",
            lineterm="",
        )
    )

    if not diff_lines:
        console.print("[yellow]No differences found.[/yellow]")
        return

    diff_text = Text()
    for line in diff_lines:
        if line.startswith(("+++", "---")):
            diff_text.append(line + "\n", style="bold")
        elif line.startswith("+"):
            diff_text.append(line + "\n", style="green")
        elif line.startswith("-"):
            diff_text.append(line + "\n", style="red")
        elif line.startswith("@@"):
            diff_text.append(line + "\n", style="cyan")
        else:
            diff_text.append(line + "\n")

    console.print(Panel(diff_text, title="Diff", border_style="blue"))


def show_side_by_side(old_text: str, new_text: str) -> None:
    """Display a side-by-side comparison of two texts using Rich.

    Args:
        old_text: The original text content.
        new_text: The new text content.
    """
    console = Console()

    table = Table(
        title="Side-by-Side Comparison",
        show_header=True,
        header_style="bold magenta",
        expand=True,
    )
    table.add_column("Current Version", style="red", ratio=1)
    table.add_column("New Version", style="green", ratio=1)

    old_lines = old_text.splitlines()
    new_lines = new_text.splitlines()

    max_lines = max(len(old_lines), len(new_lines))

    for i in range(max_lines):
        old_line = old_lines[i] if i < len(old_lines) else ""
        new_line = new_lines[i] if i < len(new_lines) else ""
        table.add_row(old_line, new_line)

    console.print(table)
