"""Typed application settings, read from environment variables."""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Variables use the WORKFORCE_API_ prefix. Real variables override the .env file."""

    model_config = SettingsConfigDict(
        env_prefix="WORKFORCE_API_",
        env_file=".env",
        extra="ignore",
    )

    environment: Literal["development", "test", "production"] = "development"
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
