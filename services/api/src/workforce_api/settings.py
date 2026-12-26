"""Typed application settings, read from environment variables."""

from typing import Literal, Self

from pydantic import Field, SecretStr, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url
from sqlalchemy.exc import ArgumentError

DRIVER = "postgresql+psycopg"
ENV_PREFIX = "WORKFORCE_API_"
PLACEHOLDER_PASSWORD = "change-me"  # The value in .env.example.


class Settings(BaseSettings):
    """Variables use the WORKFORCE_API_ prefix. Real variables override the .env file."""

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=".env",
        # Reject unknown names in .env: they are typos, or secrets this process must not hold.
        extra="forbid",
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
        if url.password == PLACEHOLDER_PASSWORD:
            raise ValueError("still has the example password; use the real one")
        return value

    @model_validator(mode="after")
    def _require_explicit_production_database(self) -> Self:
        if self.environment == "production" and "database_url" not in self.model_fields_set:
            raise ValueError(f"{ENV_PREFIX}DATABASE_URL must be set in production")
        return self

    def sqlalchemy_url(self) -> URL:
        return make_url(self.database_url.get_secret_value()).set(drivername=DRIVER)


def describe_errors(error: ValidationError, prefix: str | None = None) -> str:
    """Explain configuration errors by variable name, without showing any value."""
    lines = []
    for item in error.errors(include_input=False, include_context=False, include_url=False):
        name = str(item["loc"][0]).upper() if item["loc"] else ""
        if item["type"] == "extra_forbidden":
            lines.append(f"{name}: unknown variable in .env")
            continue
        message = item["msg"].removeprefix("Value error, ")
        lines.append(f"{prefix or ENV_PREFIX}{name}: {message}" if name else message)
    return "\n".join(lines)
