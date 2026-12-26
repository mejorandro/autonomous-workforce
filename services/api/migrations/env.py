"""Alembic environment. Uses the same settings as the API."""

from logging.config import fileConfig

from alembic import context

from workforce_api import repositories  # noqa: F401  Registers its table.
from workforce_api.database import Base, build_engine
from workforce_api.settings import Settings

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)

# Import every model module above, so autogenerate can see its tables.
target_metadata = Base.metadata


def run_offline() -> None:
    """Print SQL without connecting (alembic upgrade head --sql)."""
    context.configure(
        dialect_name="postgresql", target_metadata=target_metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()


def run_online() -> None:
    engine = build_engine(Settings())
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=target_metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_offline()
else:
    run_online()
