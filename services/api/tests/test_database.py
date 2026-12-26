import pytest
from alembic import command
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from workforce_api.app import create_app
from workforce_api.database import build_engine
from workforce_api.settings import Settings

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
def engine(database_url):
    engine = build_engine(Settings(database_url=database_url))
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


def test_project_migrations_match_the_models(alembic_config):
    command.upgrade(alembic_config, "head")
    command.check(alembic_config)

    assert len(ScriptDirectory.from_config(alembic_config).get_heads()) <= 1
    command.downgrade(alembic_config, "base")


def test_migrations_apply_and_revert_schema_changes(engine, alembic_config, tmp_path):
    """Exercise the migration environment with a migration that is not part of the project."""
    (tmp_path / "probe.py").write_text(PROBE_MIGRATION, encoding="utf-8")
    alembic_config.set_main_option("version_locations", str(tmp_path).replace("%", "%%"))

    command.upgrade(alembic_config, "head")
    assert inspect(engine).has_table("migration_probe")

    command.downgrade(alembic_config, "base")
    assert not inspect(engine).has_table("migration_probe")
