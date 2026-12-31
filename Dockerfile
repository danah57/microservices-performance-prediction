FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src/ ./src/
COPY apps/ ./apps/
COPY configs/ ./configs/
COPY loadtests/ ./loadtests/

RUN python -m pip install --no-cache-dir ".[ml,dashboard,load]"

EXPOSE 8001 8002 8003 8501

# Compose overrides this command per service.
CMD ["python", "-c", "print('Set a service command in docker-compose.yml')"]
