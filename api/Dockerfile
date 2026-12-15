# syntax=docker/dockerfile:1

# Build from the repository root:
#   docker build -t api -f api/Dockerfile .
# Run (the config is chosen at run time):
#   docker run -p 8080:8080 -e CONFIG_YAML_PATH=api/config/config.prod.yaml api

FROM python:3.15-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /bin/

ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    UV_NO_CACHE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=0 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Dependencies first, from the lock alone, so a code change reuses this layer
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY README.md ./
COPY shared/ shared/
COPY api/ api/
RUN uv sync --locked --no-dev

RUN useradd --system --no-create-home app
USER app

# Documentation only: Cloud Run ignores it and sets PORT
EXPOSE 8080

# Useful docs about deploying FastAPI:
# https://fastapi.tiangolo.com/deployment/docker/#dockerfile
# https://fastapi.tiangolo.com/advanced/behind-a-proxy

# A shell expands PORT; `exec` then makes uvicorn PID 1, so it receives SIGTERM and shuts down gracefully
CMD ["sh", "-c", "exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips='*'"]
