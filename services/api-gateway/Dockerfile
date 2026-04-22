FROM python:3.12-slim

# Install uv (pin to digest in production)
COPY --from=ghcr.io/astral-sh/uv:0.6 /uv /usr/local/bin/uv

WORKDIR /app

# Layer 1: third-party deps only (cached unless pyproject.toml or uv.lock changes)
COPY services/api-gateway/pyproject.toml services/api-gateway/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Layer 2: first-party source (relocated by Pants to root-level package dirs)
COPY api_gateway/ ./api_gateway/
COPY shared_http/ ./shared_http/
COPY shared_db/   ./shared_db/

# Ensure first-party packages are importable alongside the venv's site-packages
ENV PYTHONPATH="/app"

EXPOSE 8000
CMD [".venv/bin/python", "-m", "uvicorn", "api_gateway.main:app", "--host", "0.0.0.0", "--port", "8000"]
