"""Database connection helpers built on SQLAlchemy."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine as sa_create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


def create_engine(url: str, **kwargs: object) -> Engine:
    """Create a SQLAlchemy engine with sensible defaults."""
    defaults = {"pool_pre_ping": True, "echo": False}
    defaults.update(kwargs)  # type: ignore[arg-type]
    return sa_create_engine(url, **defaults)


@contextmanager
def get_session(engine: Engine) -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session that auto-commits or rolls back."""
    factory = sessionmaker(bind=engine)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
