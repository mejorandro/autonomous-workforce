from pathlib import Path

import pytest
from pydantic import ValidationError

from workforce_api.__main__ import main
from workforce_api.settings import Settings, describe_errors


def test_defaults_are_local_only():
    settings = Settings()

    assert settings.environment == "development"
    assert settings.host == "127.0.0.1"
    assert settings.port == 8000


def test_environment_overrides_env_file(monkeypatch):
    Path(".env").write_text(
        "WORKFORCE_API_PORT=9000\nWORKFORCE_API_ENVIRONMENT=test\n", encoding="utf-8"
    )
    monkeypatch.setenv("WORKFORCE_API_PORT", "9100")

    settings = Settings()

    assert settings.port == 9100
    assert settings.environment == "test"


@pytest.mark.parametrize(
    ("name", "value"),
    [("PORT", "0"), ("PORT", "70000"), ("PORT", "abc"), ("ENVIRONMENT", "unknown")],
)
def test_invalid_values_are_rejected(monkeypatch, name, value):
    monkeypatch.setenv(f"WORKFORCE_API_{name}", value)

    with pytest.raises(ValidationError):
        Settings()


def test_database_url_uses_the_psycopg_driver():
    settings = Settings(database_url="postgresql://user:p%40ss@db.test:5433/work")

    url = settings.sqlalchemy_url()

    assert url.drivername == "postgresql+psycopg"
    assert (url.password, url.host, url.port, url.database) == ("p@ss", "db.test", 5433, "work")


@pytest.mark.parametrize(
    "url",
    [
        "mysql://user:hunter2@localhost/work",
        "postgresql://user:hunter2@localhost",
        "postgresql://user:hunter2@localhost:port/work",
        "hunter2",
    ],
)
def test_bad_database_url_is_rejected_without_showing_it(monkeypatch, url):
    monkeypatch.setenv("WORKFORCE_API_DATABASE_URL", url)

    with pytest.raises(ValidationError) as error:
        Settings()

    assert "hunter2" not in str(error.value)


def test_password_is_hidden_when_settings_are_printed():
    settings = Settings(database_url="postgresql://user:hunter2@localhost/work")

    assert "hunter2" not in repr(settings)


def test_example_file_only_needs_a_real_password(monkeypatch):
    example = (Path(__file__).parents[1] / ".env.example").read_text(encoding="utf-8")
    Path(".env").write_text(example, encoding="utf-8")

    with pytest.raises(ValidationError) as error:
        Settings()
    assert describe_errors(error.value) == (
        "WORKFORCE_API_DATABASE_URL: still has the example password; use the real one"
    )

    Path(".env").write_text(example.replace(":change-me@", ":real@"), encoding="utf-8")
    assert Settings().sqlalchemy_url().password == "real"


def test_unknown_names_in_env_file_are_rejected_without_their_values():
    Path(".env").write_text(
        "WORKFORCE_API_DATABSE_URL=hunter2\nANTHROPIC_API_KEY=hunter2\n", encoding="utf-8"
    )

    with pytest.raises(ValidationError) as error:
        Settings()

    assert describe_errors(error.value).splitlines() == [
        "WORKFORCE_API_DATABSE_URL: unknown variable in .env",
        "ANTHROPIC_API_KEY: unknown variable in .env",
    ]


def test_production_requires_an_explicit_database(monkeypatch):
    monkeypatch.setenv("WORKFORCE_API_ENVIRONMENT", "production")

    with pytest.raises(ValidationError) as error:
        Settings()
    assert describe_errors(error.value) == ("WORKFORCE_API_DATABASE_URL must be set in production")

    monkeypatch.setenv("WORKFORCE_API_DATABASE_URL", "postgresql://app:real@db.test/work")
    assert Settings().environment == "production"


def test_startup_reports_bad_configuration_briefly(monkeypatch):
    monkeypatch.setenv("WORKFORCE_API_PORT", "hunter2")

    with pytest.raises(SystemExit) as stopped:
        main()

    message = str(stopped.value)
    assert message.startswith("Invalid configuration:\nWORKFORCE_API_PORT: ")
    assert "hunter2" not in message
