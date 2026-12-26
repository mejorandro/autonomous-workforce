"""Typed application settings, read from environment variables."""

from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url
from sqlalchemy.exc import ArgumentError

DRIVER = "postgresql+psycopg"


class Settings(BaseSettings):
    """Variables use the WORKFORCE_API_ prefix. Real variables override the .env file."""

    model_config = SettingsConfigDict(
        env_prefix="WORKFORCE_API_",
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,  # A rejected database URL may contain a password.
    )

    environment: Literal["development", "test", "production"] = "development"
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    database_url: SecretStr = SecretStr("postgresql://workforce@127.0.0.1:5432/workforce")

    @field_validator("database_url")
    @classmethod
    def _require_postgresql(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
        except (ArgumentError, ValueError):
            raise ValueError("must be a valid database URL") from None
        if url.drivername not in ("postgresql", DRIVER) or not url.database:
            raise ValueError("must look like postgresql://user:password@host:port/database")
        return value

    def sqlalchemy_url(self) -> URL:
        return make_url(self.database_url.get_secret_value()).set(drivername=DRIVER)
