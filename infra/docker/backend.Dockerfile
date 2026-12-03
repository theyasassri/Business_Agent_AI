FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /uvx /bin/

WORKDIR /app/backend

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
COPY backend/src ./src

RUN uv sync --frozen --no-dev

ENV PATH="/app/backend/.venv/bin:$PATH"

CMD ["python", "-m", "business_agent.main"]
