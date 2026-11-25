"""SQLAlchemy database engine, session factory, and schema initialization."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Declarative SQLAlchemy base class for all ORM tables."""


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine with SQLite-safe thread settings."""
    if database_url.startswith("sqlite:///"):
        db_file = database_url.removeprefix("sqlite:///")
        if db_file and db_file != ":memory:":
            Path(db_file).parent.mkdir(parents=True, exist_ok=True)
        return create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            future=True,
        )
    return create_engine(database_url, future=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a configured SQLAlchemy Session factory."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(engine: Engine) -> None:
    """Create all declared tables if they do not exist yet."""
    # Import ORM models so SQLAlchemy registers every table on Base.metadata
    from app.models import db_models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def yield_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """FastAPI dependency generator yielding and safely closing a DB session."""
    db = session_factory()
    try:
        yield db
    finally:
        db.close()
