"""Tests for the worker service."""

from __future__ import annotations

from worker.main import process_message


def test_process_message_does_not_raise() -> None:
    process_message({"id": "test-123", "payload": "hello"})
