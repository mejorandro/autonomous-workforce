"""Version 1 of the API. Feature routers are included here."""

from fastapi import APIRouter

from workforce_api.routes import repositories

router = APIRouter(prefix="/api/v1")
router.include_router(repositories.router)
