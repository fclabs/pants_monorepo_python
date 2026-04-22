"""Tests for shared_db.connection."""

from __future__ import annotations

from sqlalchemy.engine import Engine

from shared_db.connection import create_engine, get_session


def test_create_engine_returns_engine() -> None:
    engine = create_engine("sqlite:///:memory:")
    assert isinstance(engine, Engine)


def test_get_session_commits(tmp_path: object) -> None:
    engine = create_engine("sqlite:///:memory:")
    with get_session(engine) as session:
        assert session is not None
        assert session.is_active
