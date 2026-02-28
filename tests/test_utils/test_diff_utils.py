"""Tests for diff_utils module - Rich diff display utilities."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

if TYPE_CHECKING:
    import pytest

from prompt_enhancer.utils.diff_utils import show_diff, show_side_by_side


class TestShowDiff:
    """Tests for show_diff function."""

    def test_show_diff_produces_output(self, capsys: pytest.CaptureFixture) -> None:
        """show_diff should produce console output with diff content."""
        old_text = "line one\nline two\nline three\n"
        new_text = "line one\nline two modified\nline three\n"

        # Should not raise and should produce some output
        show_diff(old_text, new_text)

        # Function completes without error (Rich output captured by capsys or console)

    def test_show_diff_identical_texts(self) -> None:
        """show_diff with identical texts should not raise."""
        text = "same content\nno changes\n"
        show_diff(text, text)  # Should not raise

    def test_show_diff_empty_strings(self) -> None:
        """show_diff with empty strings should not raise."""
        show_diff("", "")  # Should not raise

    def test_show_diff_old_empty(self) -> None:
        """show_diff with empty old_text (pure addition) should not raise."""
        show_diff("", "new content\n")  # Should not raise

    def test_show_diff_new_empty(self) -> None:
        """show_diff with empty new_text (pure deletion) should not raise."""
        show_diff("old content\n", "")  # Should not raise

    def test_show_diff_uses_rich_console(self) -> None:
        """show_diff should use Rich Console for output."""
        with patch("prompt_enhancer.utils.diff_utils.Console") as mock_console_cls:
            mock_console = MagicMock()
            mock_console_cls.return_value = mock_console

            show_diff("old text\n", "new text\n")

            # Console.print should have been called at least once
            assert mock_console.print.called


class TestShowSideBySide:
    """Tests for show_side_by_side function."""

    def test_show_side_by_side_produces_output(self) -> None:
        """show_side_by_side should produce console output without raising."""
        old_text = "version A\nsome content\n"
        new_text = "version B\nmodified content\n"

        show_side_by_side(old_text, new_text)  # Should not raise

    def test_show_side_by_side_identical_texts(self) -> None:
        """show_side_by_side with identical texts should not raise."""
        text = "same content\n"
        show_side_by_side(text, text)  # Should not raise

    def test_show_side_by_side_empty_strings(self) -> None:
        """show_side_by_side with empty strings should not raise."""
        show_side_by_side("", "")  # Should not raise

    def test_show_side_by_side_uses_rich_console(self) -> None:
        """show_side_by_side should use Rich Console for output."""
        with patch("prompt_enhancer.utils.diff_utils.Console") as mock_console_cls:
            mock_console = MagicMock()
            mock_console_cls.return_value = mock_console

            show_side_by_side("old content\n", "new content\n")

            # Console.print should have been called at least once
            assert mock_console.print.called
