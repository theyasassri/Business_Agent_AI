"""Health check endpoint."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from business_agent.config import Settings, get_settings

router = APIRouter(tags=["ops"])


class HealthResponse(BaseModel):
    """Health status payload."""

    status: str
    service: str
    version: str
    env: str
    region: str
    currency: str
    timezone: str


@router.get("/health", response_model=HealthResponse)
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:  # noqa: B008
    """Return service health and active non-sensitive configuration metadata."""
    return HealthResponse(
        status="ok",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        env=settings.ENV,
        region=settings.DEFAULT_COUNTRY,
        currency=settings.DEFAULT_CURRENCY,
        timezone=settings.DEFAULT_TIMEZONE,
    )
