import asyncio
import logging
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

from app.api.deps import SessionDep
from app.core.config import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])

READINESS_TIMEOUT_SECONDS = 5


class HealthResponse(BaseModel):
    status: Literal["ok"]
    app: str
    version: str
    environment: str


class ReadinessResponse(BaseModel):
    status: Literal["ready", "unavailable"]
    checks: dict[str, Literal["ok", "error"]]


@router.get("/health", response_model=HealthResponse, summary="Liveness check")
def health() -> HealthResponse:
    """Tells load balancers and monitors that the API process is alive."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ReadinessResponse, "description": "A dependency is not reachable"}},
    summary="Readiness check",
)
async def ready(session: SessionDep):
    """Answers 200 only if the API can really reach the services it needs."""
    try:
        async with asyncio.timeout(READINESS_TIMEOUT_SECONDS):
            await session.execute(text("SELECT 1"))
        database = "ok"
    except Exception as error:
        # The reason goes to the log (one line, the dashboard checks every few seconds).
        # The response never says why, so it cannot leak details.
        logger.warning("Readiness check: database not reachable (%s: %s)", type(error).__name__, error)
        logger.debug("Readiness check failure details", exc_info=True)
        database = "error"

    body = ReadinessResponse(
        status="ready" if database == "ok" else "unavailable",
        checks={"database": database},
    )
    if body.status == "ready":
        return body
    return JSONResponse(status_code=503, content=body.model_dump())