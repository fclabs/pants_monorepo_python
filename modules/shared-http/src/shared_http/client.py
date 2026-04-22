"""Reusable HTTP client wrapper around httpx."""

from __future__ import annotations

from typing import Any

import httpx


class BaseClient:
    """Thin wrapper around httpx.AsyncClient with common defaults."""

    def __init__(self, base_url: str, timeout: float = 30.0) -> None:
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout)

    async def get(self, path: str, **kwargs: Any) -> httpx.Response:
        response = await self._client.get(path, **kwargs)
        response.raise_for_status()
        return response

    async def post(self, path: str, **kwargs: Any) -> httpx.Response:
        response = await self._client.post(path, **kwargs)
        response.raise_for_status()
        return response

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> BaseClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()
