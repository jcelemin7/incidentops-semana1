FROM python:3.12-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.12.9 /uv /uvx /bin/

WORKDIR /app
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1
ENV PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --locked --no-dev --no-editable
RUN useradd --create-home --uid 10001 appuser
ENV UV_CACHE_DIR=/home/appuser/.cache/uv
USER appuser

EXPOSE 8000
CMD ["uv", "run", "--no-sync", "uvicorn", "src.adapters.inbound.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS tracing
USER root
RUN uv sync --locked --no-dev --group eval --no-editable
USER appuser

FROM base AS production
