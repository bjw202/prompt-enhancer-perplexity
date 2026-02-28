"""Storage layer for the Stock Analysis Prompt Enhancer.

Provides SQLite-backed persistence for prompt versions, evaluations,
failure records, and A/B test results.
"""

from prompt_enhancer.storage.db import init_db

__all__ = ["init_db"]
