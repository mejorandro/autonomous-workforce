"""Liveness and readiness endpoints."""

from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel

from workforce_api.database import is_reachable

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ReadyResponse(BaseModel):
    database: Literal["ok", "unavailable"]


@router.get("/health")
async def health() -> HealthResponse:
    """Report that the process is serving requests. Dependencies are not checked."""
    return HealthResponse()


@router.get("/ready", responses={503: {"model": ReadyResponse}})
def ready(request: Request, response: Response) -> ReadyResponse:
    """Report whether the database accepts queries. Migrations are not checked."""
    if is_reachable(request.app.state.engine):
        return ReadyResponse(database="ok")
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadyResponse(database="unavailable")
