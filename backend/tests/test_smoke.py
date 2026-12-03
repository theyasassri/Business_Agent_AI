"""Smoke tests for P0.1 backend skeleton."""

import business_agent
from business_agent.main import main


def test_package_import() -> None:
    """Verify the business_agent package is importable."""
    assert business_agent is not None


def test_main_callable(capsys: object) -> None:
    """Verify main entrypoint runs without error."""
    main()
