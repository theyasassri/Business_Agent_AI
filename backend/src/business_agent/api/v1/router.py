"""Top-level API v1 router."""

from fastapi import APIRouter

from business_agent.api.v1.auth import router as auth_router
from business_agent.api.v1.health import router as health_router
from business_agent.api.v1.promises import router as promises_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(promises_router)
