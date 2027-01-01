FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DEFAULT_TIMEOUT=60 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src/ ./src/

# Demo shop services: a small image with only what they need.
# The cache mount keeps finished downloads, so an interrupted build can resume.
FROM base AS shop
RUN --mount=type=cache,target=/root/.cache/pip python -m pip install ".[demo]"
COPY examples/ ./examples/
USER 10001

# Dashboard, load tests and, later, the API.
FROM base AS platform
RUN --mount=type=cache,target=/root/.cache/pip python -m pip install ".[ml,dashboard,load]"
COPY examples/ ./examples/
COPY dashboard/ ./dashboard/
