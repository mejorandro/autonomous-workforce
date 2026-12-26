"""Application factory."""

from importlib.metadata import version

from fastapi import FastAPI

from workforce_api.routes import health, v1
from workforce_api.settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(title="Autonomous Workforce API", version=version("workforce-api"))
    app.state.settings = settings or Settings()
    app.include_router(health.router)
    app.include_router(v1.router)
    return app
