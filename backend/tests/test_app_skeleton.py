"""Tests for P0.3 FastAPI skeleton: settings, logging, errors, CORS, rate limit, /health."""

import json
import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from business_agent.config import Settings
from business_agent.core.errors import AppError
from business_agent.core.logging import JsonLogFormatter, set_trace_id
from business_agent.main import create_app


def _make_test_app(**overrides: object) -> FastAPI:
    settings = Settings(ENV="test", RATE_LIMIT_ENABLED=False, **overrides)  # type: ignore[arg-type]
    return create_app(settings=settings)


def test_health_endpoints() -> None:
    """Both /health and /api/v1/health return expected metadata and X-Trace-Id."""
    client = TestClient(_make_test_app())

    for path in ("/health", "/api/v1/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["env"] == "test"
        assert data["region"] == "LK"
        assert data["currency"] == "LKR"
        assert data["timezone"] == "Asia/Colombo"
        assert resp.headers.get("X-Trace-Id")


def test_trace_id_propagation_and_structured_logging() -> None:
    """Incoming X-Trace-Id is echoed in response headers and JSON logs."""
    client = TestClient(_make_test_app())
    resp = client.get("/health", headers={"X-Trace-Id": "req-trace-123"})
    assert resp.status_code == 200
    assert resp.headers["X-Trace-Id"] == "req-trace-123"

    formatter = JsonLogFormatter()
    set_trace_id("log-trace-456")
    try:
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="hello",
            args=(),
            exc_info=None,
        )
        parsed = json.loads(formatter.format(record))
        assert parsed["trace_id"] == "log-trace-456"
        assert parsed["message"] == "hello"
        assert parsed["level"] == "INFO"
    finally:
        set_trace_id(None)


def test_standard_error_responses() -> None:
    """AppError, validation errors, and 404s use the standard ErrorResponse envelope."""
    test_app = _make_test_app()

    class EchoBody(BaseModel):
        count: int

    @test_app.post("/test-echo")
    def _echo(body: EchoBody) -> dict[str, int]:
        return {"count": body.count}

    @test_app.get("/test-app-error")
    def _boom() -> None:
        raise AppError(code="custom_fail", message="Something failed", status_code=409)

    client = TestClient(test_app)

    not_found = client.get("/does-not-exist", headers={"X-Trace-Id": "err-trace-1"})
    assert not_found.status_code == 404
    nf_body = not_found.json()
    assert nf_body["error"]["code"] == "http_404"
    assert nf_body["error"]["trace_id"] == "err-trace-1"

    invalid = client.post("/test-echo", json={"count": "not-an-int"})
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"

    app_err = client.get("/test-app-error")
    assert app_err.status_code == 409
    assert app_err.json()["error"]["code"] == "custom_fail"
    assert app_err.json()["error"]["message"] == "Something failed"


def test_cors_headers() -> None:
    """Configured CORS origins receive Access-Control-Allow-Origin headers."""
    client = TestClient(_make_test_app(CORS_ORIGINS=["https://app.example.com"]))
    resp = client.options(
        "/health",
        headers={
            "Origin": "https://app.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "https://app.example.com"


def test_rate_limit_middleware() -> None:
    """Requests exceeding RATE_LIMIT_REQUESTS receive 429 with Retry-After and ErrorResponse."""
    test_app = create_app(
        settings=Settings(
            ENV="test",
            RATE_LIMIT_ENABLED=True,
            RATE_LIMIT_REQUESTS=2,
            RATE_LIMIT_WINDOW_SECONDS=60,
        )
    )

    @test_app.get("/limited")
    def _limited() -> dict[str, str]:
        return {"ok": "yes"}

    client = TestClient(test_app)
    assert client.get("/limited").status_code == 200
    assert client.get("/limited").status_code == 200

    blocked = client.get("/limited", headers={"X-Trace-Id": "rl-trace"})
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1
    assert blocked.json()["error"]["code"] == "rate_limit_exceeded"
    assert blocked.json()["error"]["trace_id"] == "rl-trace"


def test_settings_rejects_default_jwt_secret_in_prod() -> None:
    """Non-dev environments must not start with the placeholder JWT_SECRET."""
    with pytest.raises(ValidationError):
        Settings(ENV="prod", JWT_SECRET="change-me")
