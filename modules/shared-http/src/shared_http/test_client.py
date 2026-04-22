"""Tests for shared_http.client."""

from __future__ import annotations

from shared_http.client import BaseClient


def test_base_client_init() -> None:
    client = BaseClient(base_url="https://example.com", timeout=10.0)
    assert client._client.base_url == "https://example.com"
    assert client._client.timeout.connect == 10.0
