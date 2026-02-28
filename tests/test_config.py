"""Unit tests for configuration management."""

import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from prompt_enhancer.config import Settings


class TestSettings:
    """Tests for Settings configuration."""

    def test_settings_loads_from_env(self, mock_env_vars: dict, tmp_path) -> None:
        """Test that Settings loads from .env file successfully."""
        # Set the environment file path
        env_content = (
            "PPLX_API_KEY=pplx_test_key_123\n"
            "ANTHROPIC_API_KEY=sk-ant-test-key-456\n"
            "OPENAI_API_KEY=sk-openai-test-key-789\n"
        )
        env_file = tmp_path / ".env"
        env_file.write_text(env_content)

        # Change to tmp_path to test loading from local .env
        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            settings = Settings()
            assert settings.pplx_api_key == "pplx_test_key_123"
            assert settings.anthropic_api_key == "sk-ant-test-key-456"
            assert settings.openai_api_key == "sk-openai-test-key-789"
        finally:
            os.chdir(original_cwd)

    def test_settings_loads_with_custom_env_file(self, tmp_path) -> None:
        """Test loading Settings with a custom .env file path."""
        env_file = tmp_path / "custom.env"
        env_file.write_text(
            "PPLX_API_KEY=custom_pplx_key\n"
            "ANTHROPIC_API_KEY=custom_anthropic_key\n"
            "OPENAI_API_KEY=custom_openai_key\n"
            "MAX_ITERATIONS=15\n"
        )

        # Create Settings with custom env_file
        class CustomSettings(Settings):
            model_config = Settings.model_config.copy()

        # Set environment variable for custom env file
        original_env = os.environ.get("ENV_FILE")
        try:
            os.chdir(tmp_path)
            settings = Settings(_env_file=str(env_file))
            assert settings.pplx_api_key == "custom_pplx_key"
            assert settings.anthropic_api_key == "custom_anthropic_key"
            assert settings.openai_api_key == "custom_openai_key"
            assert settings.max_iterations == 15  # Loaded from custom env file
        finally:
            if original_env is not None:
                os.environ["ENV_FILE"] = original_env

    def test_settings_fails_on_missing_pplx_key(self, tmp_path, monkeypatch) -> None:
        """Test that Settings fails fast when PPLX_API_KEY is missing."""
        # Create empty env file
        env_file = tmp_path / ".env"
        env_file.write_text("")

        # Clear environment variables
        monkeypatch.delenv("PPLX_API_KEY", raising=False)
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            assert "PPLX_API_KEY" in str(exc_info.value)
        finally:
            os.chdir(original_cwd)

    def test_settings_fails_on_missing_anthropic_key(self, tmp_path, monkeypatch) -> None:
        """Test that Settings fails fast when ANTHROPIC_API_KEY is missing."""
        env_file = tmp_path / ".env"
        env_file.write_text("PPLX_API_KEY=test_key\n")

        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            assert "ANTHROPIC_API_KEY" in str(exc_info.value)
        finally:
            os.chdir(original_cwd)

    def test_settings_fails_on_missing_openai_key(self, tmp_path, monkeypatch) -> None:
        """Test that Settings fails fast when OPENAI_API_KEY is missing."""
        env_file = tmp_path / ".env"
        env_file.write_text(
            "PPLX_API_KEY=test_key\n"
            "ANTHROPIC_API_KEY=test_key\n"
        )

        monkeypatch.delenv("OPENAI_API_KEY", raising=False)

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            assert "OPENAI_API_KEY" in str(exc_info.value)
        finally:
            os.chdir(original_cwd)

    def test_settings_defaults(self) -> None:
        """Test default values for workflow parameters."""
        # We need to provide required API keys via environment
        os.environ["PPLX_API_KEY"] = "test_pplx"
        os.environ["ANTHROPIC_API_KEY"] = "test_anthropic"
        os.environ["OPENAI_API_KEY"] = "test_openai"

        try:
            settings = Settings()
            assert settings.max_iterations == 5
            assert settings.target_score == 85.0
            assert settings.min_improvement_threshold == 2.0
            assert settings.consecutive_failure_limit == 3
            assert settings.analyst_model == "sonar-pro"
            assert settings.investor_model == "claude-sonnet-4-20250514"
            assert settings.optimizer_model == "gpt-4o"
            assert settings.guardian_model == "gpt-4o"
            assert settings.ab_judge_model == "gpt-4o"
            assert settings.db_path == "data/prompt_enhancer.db"
            assert settings.prompt_path == "docs/prompt.md"
        finally:
            # Clean up environment
            os.environ.pop("PPLX_API_KEY", None)
            os.environ.pop("ANTHROPIC_API_KEY", None)
            os.environ.pop("OPENAI_API_KEY", None)

    def test_settings_custom_values(self, tmp_path, monkeypatch) -> None:
        """Test Settings with custom values from environment."""
        env_file = tmp_path / ".env"
        env_file.write_text(
            "PPLX_API_KEY=test_key\n"
            "ANTHROPIC_API_KEY=test_key\n"
            "OPENAI_API_KEY=test_key\n"
            "MAX_ITERATIONS=10\n"
            "TARGET_SCORE=90.0\n"
            "MIN_IMPROVEMENT_THRESHOLD=3.0\n"
            "CONSECUTIVE_FAILURE_LIMIT=5\n"
        )

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            settings = Settings()
            assert settings.max_iterations == 10
            assert settings.target_score == 90.0
            assert settings.min_improvement_threshold == 3.0
            assert settings.consecutive_failure_limit == 5
        finally:
            os.chdir(original_cwd)

    def test_max_iterations_validation(self, tmp_path, monkeypatch) -> None:
        """Test that max_iterations must be at least 1."""
        env_file = tmp_path / ".env"
        env_file.write_text(
            "PPLX_API_KEY=test_key\n"
            "ANTHROPIC_API_KEY=test_key\n"
            "OPENAI_API_KEY=test_key\n"
            "MAX_ITERATIONS=0\n"  # Invalid: must be >= 1
        )

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            assert "Must be at least 1" in str(exc_info.value)
        finally:
            os.chdir(original_cwd)

    def test_consecutive_failure_limit_validation(self, tmp_path, monkeypatch) -> None:
        """Test that consecutive_failure_limit must be at least 1."""
        env_file = tmp_path / ".env"
        env_file.write_text(
            "PPLX_API_KEY=test_key\n"
            "ANTHROPIC_API_KEY=test_key\n"
            "OPENAI_API_KEY=test_key\n"
            "CONSECUTIVE_FAILURE_LIMIT=0\n"  # Invalid: must be >= 1
        )

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            assert "Must be at least 1" in str(exc_info.value)
        finally:
            os.chdir(original_cwd)

    def test_target_score_validation_negative(self, tmp_path, monkeypatch) -> None:
        """Test that target_score must be between 0 and 100."""
        env_file = tmp_path / ".env"
        env_file.write_text(
            "PPLX_API_KEY=test_key\n"
            "ANTHROPIC_API_KEY=test_key\n"
            "OPENAI_API_KEY=test_key\n"
            "TARGET_SCORE=-10.0\n"  # Invalid: must be >= 0
        )

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            assert "Must be between 0 and 100" in str(exc_info.value)
        finally:
            os.chdir(original_cwd)

    def test_target_score_validation_over_100(self, tmp_path, monkeypatch) -> None:
        """Test that target_score must be between 0 and 100."""
        env_file = tmp_path / ".env"
        env_file.write_text(
            "PPLX_API_KEY=test_key\n"
            "ANTHROPIC_API_KEY=test_key\n"
            "OPENAI_API_KEY=test_key\n"
            "TARGET_SCORE=150.0\n"  # Invalid: must be <= 100
        )

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            assert "Must be between 0 and 100" in str(exc_info.value)
        finally:
            os.chdir(original_cwd)

    def test_min_improvement_threshold_validation_negative(self, tmp_path, monkeypatch) -> None:
        """Test that min_improvement_threshold must be between 0 and 100."""
        env_file = tmp_path / ".env"
        env_file.write_text(
            "PPLX_API_KEY=test_key\n"
            "ANTHROPIC_API_KEY=test_key\n"
            "OPENAI_API_KEY=test_key\n"
            "MIN_IMPROVEMENT_THRESHOLD=-5.0\n"  # Invalid
        )

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            assert "Must be between 0 and 100" in str(exc_info.value)
        finally:
            os.chdir(original_cwd)

    def test_settings_from_environment_variables(self, monkeypatch) -> None:
        """Test that Settings can be loaded from environment variables."""
        monkeypatch.setenv("PPLX_API_KEY", "env_pplx_key")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "env_anthropic_key")
        monkeypatch.setenv("OPENAI_API_KEY", "env_openai_key")

        try:
            settings = Settings()
            assert settings.pplx_api_key == "env_pplx_key"
            assert settings.anthropic_api_key == "env_anthropic_key"
            assert settings.openai_api_key == "env_openai_key"
        finally:
            monkeypatch.delenv("PPLX_API_KEY")
            monkeypatch.delenv("ANTHROPIC_API_KEY")
            monkeypatch.delenv("OPENAI_API_KEY")

    def test_env_file_overrides_defaults(self, tmp_path, monkeypatch) -> None:
        """Test that .env file values override defaults."""
        env_file = tmp_path / ".env"
        env_file.write_text(
            "PPLX_API_KEY=test_key\n"
            "ANTHROPIC_API_KEY=test_key\n"
            "OPENAI_API_KEY=test_key\n"
            "DB_PATH=/custom/path/to/db.sqlite\n"
            "PROMPT_PATH=/custom/path/to/prompt.md\n"
        )

        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            settings = Settings()
            assert settings.db_path == "/custom/path/to/db.sqlite"
            assert settings.prompt_path == "/custom/path/to/prompt.md"
        finally:
            os.chdir(original_cwd)
