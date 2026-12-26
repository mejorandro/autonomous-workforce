"""Database engine and declarative base.

The engine is synchronous on purpose: psycopg's async mode does not work with the default
Windows event loop. Endpoints that use the database must be plain ``def`` functions, which
FastAPI runs in a thread pool.
"""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import Engine, MetaData, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session

from workforce_api.settings import Settings

CONNECT_TIMEOUT_SECONDS = 3


class Base(DeclarativeBase):
    """Base for all models. Fixed constraint names keep migrations predictable."""

    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


def build_engine(settings: Settings) -> Engine:
    """Create the engine. No connection is opened until it is first used."""
    return create_engine(
        settings.sqlalchemy_url(),
        pool_pre_ping=True,
        connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
    )


def is_reachable(engine: Engine) -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return False
    return True


def _get_session(request: Request) -> Iterator[Session]:
    """One session per request. Uncommitted work is rolled back when it closes."""
    with Session(request.app.state.engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(_get_session)]
