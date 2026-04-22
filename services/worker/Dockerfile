FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.6 /uv /usr/local/bin/uv

WORKDIR /app

# Layer 1: third-party deps
COPY services/worker/pyproject.toml services/worker/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Layer 2: first-party source (relocated by Pants to root-level package dirs)
COPY worker/    ./worker/
COPY shared_db/ ./shared_db/

ENV PYTHONPATH="/app"

CMD [".venv/bin/python", "-m", "worker.main"]
