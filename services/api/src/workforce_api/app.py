"""Application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version

from fastapi import FastAPI

from workforce_api.database import build_engine
from workforce_api.errors import add_error_handlers
from workforce_api.routes import health, v1
from workforce_api.settings import Settings


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    app.state.engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(
        title="Autonomous Workforce API",
        version=version("workforce-api"),
        lifespan=_lifespan,
    )
    app.state.settings = settings
    app.state.engine = build_engine(settings)
    add_error_handlers(app)
    app.include_router(health.router)
    app.include_router(v1.router)
    return app
