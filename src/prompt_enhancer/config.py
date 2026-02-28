"""Configuration management using pydantic-settings."""

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # API Keys (required)
    pplx_api_key: str = Field(..., alias="PPLX_API_KEY")
    anthropic_api_key: str = Field(..., alias="ANTHROPIC_API_KEY")
    openai_api_key: str = Field(..., alias="OPENAI_API_KEY")

    # Workflow Parameters
    max_iterations: int = 5
    target_score: float = 85.0
    min_improvement_threshold: float = 2.0
    consecutive_failure_limit: int = 3

    # Model Configuration
    analyst_model: str = "sonar-pro"
    investor_model: str = "claude-sonnet-4-20250514"
    optimizer_model: str = "gpt-4o"
    guardian_model: str = "gpt-4o"
    ab_judge_model: str = "gpt-4o"

    # Paths
    db_path: str = "data/prompt_enhancer.db"
    prompt_path: str = "docs/prompt.md"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("max_iterations", "consecutive_failure_limit")
    @classmethod
    def validate_positive_int(cls, v: int) -> int:
        """Ensure iteration-related values are positive integers."""
        if v < 1:
            raise ValueError("Must be at least 1")
        return v

    @field_validator("target_score", "min_improvement_threshold")
    @classmethod
    def validate_score_range(cls, v: float) -> float:
        """Ensure score values are in valid range."""
        if not 0 <= v <= 100:
            raise ValueError("Must be between 0 and 100")
        return v
