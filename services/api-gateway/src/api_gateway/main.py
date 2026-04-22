"""FastAPI application entrypoint."""

from __future__ import annotations

import uvicorn
from fastapi import FastAPI

app = FastAPI(title="API Gateway")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def run() -> None:
    """Entry point for `uv run api-gateway` (see [project.scripts])."""
    uvicorn.run("api_gateway.main:app", host="0.0.0.0", port=8000, reload=True)
