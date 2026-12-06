"""Smoke tests for backend package and FastAPI app factory."""

import business_agent
from business_agent.main import app, create_app


def test_package_import() -> None:
    """Verify the business_agent package is importable."""
    assert business_agent is not None


def test_app_factory_returns_fastapi_app() -> None:
    """Verify app factory creates a configured FastAPI instance."""
    created = create_app()
    assert created.title == app.title
