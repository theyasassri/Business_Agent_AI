"""FastAPI application factory and CLI entrypoint."""

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from business_agent.api.v1.health import router as health_router
from business_agent.api.v1.router import api_v1_router
from business_agent.config import Settings, get_settings
from business_agent.core.errors import register_exception_handlers
from business_agent.core.logging import configure_logging
from business_agent.core.middleware import (
    AuditLogMiddleware,
    RateLimitMiddleware,
    TraceIDMiddleware,
)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.LOG_LEVEL)

    application = FastAPI(
        title=resolved_settings.APP_NAME,
        version=resolved_settings.APP_VERSION,
    )

    if settings is not None:
        application.dependency_overrides[get_settings] = lambda: resolved_settings

    register_exception_handlers(application)

    # Middleware order: last added = outermost (TraceIDMiddleware runs first).
    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(
        RateLimitMiddleware,
        enabled=resolved_settings.RATE_LIMIT_ENABLED,
        max_requests=resolved_settings.RATE_LIMIT_REQUESTS,
        window_seconds=resolved_settings.RATE_LIMIT_WINDOW_SECONDS,
    )
    application.add_middleware(
        AuditLogMiddleware,
        enabled=True,
    )
    application.add_middleware(TraceIDMiddleware)

    application.include_router(health_router)
    application.include_router(api_v1_router)

    return application


app = create_app()


def main() -> None:
    """Run the FastAPI server using uvicorn."""
    settings = get_settings()
    uvicorn.run(
        "business_agent.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.ENV == "dev",
    )
