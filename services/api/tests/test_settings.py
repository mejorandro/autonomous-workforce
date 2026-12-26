from pathlib import Path

import pytest
from pydantic import ValidationError

from workforce_api.settings import Settings


def test_defaults_are_local_only():
    settings = Settings()

    assert settings.environment == "development"
    assert settings.host == "127.0.0.1"
    assert settings.port == 8000


def test_environment_overrides_env_file(monkeypatch):
    Path(".env").write_text(
        "WORKFORCE_API_PORT=9000\nWORKFORCE_API_ENVIRONMENT=production\n", encoding="utf-8"
    )
    monkeypatch.setenv("WORKFORCE_API_PORT", "9100")

    settings = Settings()

    assert settings.port == 9100
    assert settings.environment == "production"


@pytest.mark.parametrize(
    ("name", "value"),
    [("PORT", "0"), ("PORT", "70000"), ("PORT", "abc"), ("ENVIRONMENT", "unknown")],
)
def test_invalid_values_are_rejected(monkeypatch, name, value):
    monkeypatch.setenv(f"WORKFORCE_API_{name}", value)

    with pytest.raises(ValidationError):
        Settings()
