"""SQLAlchemy database engine, session factory, and schema initialization."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.models.migrations import run_migrations


class Base(DeclarativeBase):
    """Declarative SQLAlchemy base class for all ORM tables."""


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine supporting SQLite (dev) and PostgreSQL (production)."""
    if database_url.startswith("sqlite:///"):
        db_file = database_url.removeprefix("sqlite:///")
        if db_file and db_file != ":memory:":
            Path(db_file).parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    return create_engine(database_url, pool_pre_ping=True, future=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a configured SQLAlchemy Session factory."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(engine: Engine) -> None:
    """Run idempotent schema migrations and ensure all declared tables exist."""
    run_migrations(engine)


def yield_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """FastAPI dependency generator yielding and safely closing a DB session."""
    db = session_factory()
    try:
        yield db
    finally:
        db.close()
