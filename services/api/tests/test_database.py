from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from workforce_api.app import create_app
from workforce_api.database import build_engine
from workforce_api.settings import Settings

ALEMBIC_INI = Path(__file__).parents[1] / "alembic.ini"

PROBE_MIGRATION = """
import sqlalchemy as sa
from alembic import op

revision = "probe"
down_revision = None


def upgrade():
    op.create_table("migration_probe", sa.Column("id", sa.Integer, primary_key=True))


def downgrade():
    op.drop_table("migration_probe")
"""


@pytest.fixture
def engine(database_url, monkeypatch):
    monkeypatch.setenv("WORKFORCE_API_DATABASE_URL", database_url)
    engine = build_engine(Settings())
    yield engine
    engine.dispose()


def test_ready_when_database_answers(database_url):
    with TestClient(create_app(Settings(database_url=database_url))) as client:
        response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"database": "ok"}


def test_not_ready_when_database_is_down(client):
    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"database": "unavailable"}


def test_project_migrations_match_the_models(engine):
    config = Config(ALEMBIC_INI)

    command.upgrade(config, "head")
    command.check(config)

    assert len(ScriptDirectory.from_config(config).get_heads()) <= 1
    command.downgrade(config, "base")


def test_migrations_apply_and_revert_schema_changes(engine, tmp_path):
    """Exercise the migration environment with a migration that is not part of the project."""
    (tmp_path / "probe.py").write_text(PROBE_MIGRATION, encoding="utf-8")
    config = Config(ALEMBIC_INI)
    config.set_main_option("version_locations", str(tmp_path).replace("%", "%%"))

    command.upgrade(config, "head")
    assert inspect(engine).has_table("migration_probe")

    command.downgrade(config, "base")
    assert not inspect(engine).has_table("migration_probe")
