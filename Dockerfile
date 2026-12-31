# syntax=docker/dockerfile:1
# One image for all six programs. Which one it is, and which keys it gets, is in compose.prod.yaml.
FROM python:3.14.10-slim-trixie AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=0
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked

FROM python:3.14.10-slim-trixie AS runtime
ARG VERSION=dev
ENV PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH" VERSION=$VERSION
RUN useradd --system --uid 10001 --no-log-init helper && install -d -o helper /app/traces
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY desk desk
COPY migrations migrations
COPY data data
COPY web web
USER 10001
CMD ["uvicorn", "desk.api:app", "--host", "0.0.0.0", "--port", "8000"]
