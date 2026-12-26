"""Worker settings, read from environment variables only."""

import os
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="WORKFORCE_WORKER_", hide_input_in_errors=True)

    workspaces_dir: Path = Path.home() / ".autonomous-workforce" / "workspaces"
    clone_timeout_seconds: int = Field(default=600, ge=1, le=3600)

    @field_validator("workspaces_dir")
    @classmethod
    def _require_absolute(cls, value: Path) -> Path:
        if not value.is_absolute():
            raise ValueError("must be an absolute path")
        return value


def read_git_credential(name: str) -> str | None:
    """Read a token when it is needed. It is never kept in settings."""
    return os.environ.get(name) or None
