# Multi-stage Dockerfile for ATHENA Quantitative Research Platform
FROM python:3.11-slim AS builder

WORKDIR /app

# Install system build tools for C-extensions
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir --prefix=/install .

FROM python:3.11-slim AS runner

WORKDIR /app

# Copy installed dependencies and package from builder
COPY --from=builder /install /usr/local
COPY . /app

EXPOSE 8000

ENV ATHENA_HOST=0.0.0.0
ENV ATHENA_PORT=8000
ENV ATHENA_ROOT_DIR=/app

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD curl -f http://localhost:8000/api/v1/health || exit 1

CMD ["python", "-m", "uvicorn", "athena.workspace.server.app:create_workspace_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
