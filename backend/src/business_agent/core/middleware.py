"""HTTP middlewares: trace_id propagation and configurable rate limiting."""

import logging
import time
import uuid
from collections import defaultdict, deque

from fastapi import Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

from business_agent.core.errors import build_error_response
from business_agent.core.logging import set_trace_id

logger = logging.getLogger(__name__)

TRACE_ID_HEADER = "X-Trace-Id"


class TraceIDMiddleware(BaseHTTPMiddleware):
    """Assign or propagate X-Trace-Id and emit structured request access logs."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        incoming_trace_id = request.headers.get(TRACE_ID_HEADER)
        trace_id = (
            incoming_trace_id.strip()
            if incoming_trace_id and incoming_trace_id.strip()
            else uuid.uuid4().hex
        )
        set_trace_id(trace_id)

        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.info(
                "HTTP request processed",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "duration_ms": duration_ms,
                },
            )
            set_trace_id(None)

        response.headers[TRACE_ID_HEADER] = trace_id
        return response


class InMemoryRateLimiter:
    """Thread-safe-enough single-process sliding window rate limiter for dev/tests."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._buckets[key]

        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= self.max_requests:
            retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
            return False, retry_after

        bucket.append(now)
        return True, 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Enforce per-client request rate limits with standard ErrorResponse."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        enabled: bool,
        max_requests: int,
        window_seconds: int,
        exempt_paths: set[str] | None = None,
    ) -> None:
        super().__init__(app)
        self.enabled = enabled
        self.limiter = InMemoryRateLimiter(
            max_requests=max_requests,
            window_seconds=window_seconds,
        )
        self.exempt_paths = exempt_paths or {"/health", "/api/v1/health"}

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not self.enabled or request.url.path in self.exempt_paths:
            return await call_next(request)

        client_host = request.client.host if request.client else "unknown"
        allowed, retry_after = self.limiter.check(client_host)
        if not allowed:
            return build_error_response(
                code="rate_limit_exceeded",
                message="Too many requests. Please retry later.",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                details={"retry_after_seconds": retry_after},
                headers={"Retry-After": str(retry_after)},
            )

        return await call_next(request)
