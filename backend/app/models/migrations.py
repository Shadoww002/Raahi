"""Idempotent database schema migrations supporting SQLite and PostgreSQL upgrades."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Engine, inspect, text

from app.core.logging import get_logger

logger = get_logger("migrations")


def _get_existing_columns(engine: Engine, table_name: str) -> set[str]:
    inspector = inspect(engine)
    if not inspector.has_table(table_name):
        return set()
    return {str(col["name"]) for col in inspector.get_columns(table_name)}


def _add_column_if_missing(engine: Engine, table: str, column: str, ddl_type: str) -> None:
    cols = _get_existing_columns(engine, table)
    if not cols or column in cols:
        return
    logger.info("Applying schema upgrade: ADD COLUMN %s.%s (%s)", table, column, ddl_type)
    with engine.begin() as conn:
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}"))


def _create_index_if_missing(engine: Engine, index_name: str, table: str, column: str) -> None:
    inspector = inspect(engine)
    if not inspector.has_table(table):
        return
    existing_idx = {idx.get("name") for idx in inspector.get_indexes(table)}
    if index_name in existing_idx:
        return
    with engine.begin() as conn:
        conn.execute(text(f"CREATE INDEX IF NOT EXISTS {index_name} ON {table} ({column})"))


def _migration_0001_base(engine: Engine) -> None:
    from app.models.db import Base
    from app.models import db_models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def _migration_0002_ownership_and_revisions(engine: Engine) -> None:
    bool_false = "0" if engine.dialect.name == "sqlite" else "FALSE"

    _add_column_if_missing(engine, "trip_profiles", "owner_id", "VARCHAR(64) NOT NULL DEFAULT 'legacy_unassigned'")
    _add_column_if_missing(engine, "trip_profiles", "traveler_email", "VARCHAR(160) NOT NULL DEFAULT ''")
    _add_column_if_missing(engine, "trip_profiles", "is_demo", f"BOOLEAN NOT NULL DEFAULT {bool_false}")
    _create_index_if_missing(engine, "ix_trip_profiles_owner_id", "trip_profiles", "owner_id")
    _create_index_if_missing(engine, "ix_trip_profiles_traveler_email", "trip_profiles", "traveler_email")

    _add_column_if_missing(engine, "trip_plans", "owner_id", "VARCHAR(64) NOT NULL DEFAULT 'legacy_unassigned'")
    _add_column_if_missing(engine, "trip_plans", "share_token", "VARCHAR(64)")
    _add_column_if_missing(engine, "trip_plans", "version", "INTEGER NOT NULL DEFAULT 1")
    _add_column_if_missing(engine, "trip_plans", "is_demo", f"BOOLEAN NOT NULL DEFAULT {bool_false}")
    _add_column_if_missing(engine, "trip_plans", "history_json", "TEXT NOT NULL DEFAULT '[]'")
    _create_index_if_missing(engine, "ix_trip_plans_owner_id", "trip_plans", "owner_id")
    # Unique index if absent
    inspector = inspect(engine)
    if inspector.has_table("trip_plans"):
        existing_idx = {idx.get("name") for idx in inspector.get_indexes("trip_plans")}
        if "ix_trip_plans_share_token" not in existing_idx:
            with engine.begin() as conn:
                conn.execute(
                    text("CREATE UNIQUE INDEX IF NOT EXISTS ix_trip_plans_share_token ON trip_plans (share_token)")
                )

    _add_column_if_missing(engine, "trip_expenses", "owner_id", "VARCHAR(64) NOT NULL DEFAULT 'legacy_unassigned'")
    _create_index_if_missing(engine, "ix_trip_expenses_owner_id", "trip_expenses", "owner_id")


def _migration_0003_places_and_plan_stops(engine: Engine) -> None:
    from app.models.db import Base
    from app.models import db_models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def _migration_0004_saved_places(engine: Engine) -> None:
    from app.models.db import Base
    from app.models import db_models  # noqa: F401

    Base.metadata.create_all(bind=engine)


MIGRATIONS: list[tuple[str, str, callable]] = [
    ("0001_base_tables", "Create base SQLAlchemy schema tables", _migration_0001_base),
    ("0002_ownership_and_revisions", "Add owner_id, share_token, history_json & demo flags", _migration_0002_ownership_and_revisions),
    ("0003_plan_stops_and_accounts", "Ensure user_accounts, plan_stops & indexes exist", _migration_0003_places_and_plan_stops),
    ("0004_saved_places", "Add saved_places bookmark table", _migration_0004_saved_places),
]


def run_migrations(engine: Engine) -> list[str]:
    """Run all unapplied database migrations in order and return newly applied version IDs."""
    from app.models.db_models import SchemaMigrationORM

    SchemaMigrationORM.__table__.create(bind=engine, checkfirst=True)
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT version FROM schema_migrations")).fetchall()
        applied = {str(r[0]) for r in rows}

    newly_applied: list[str] = []
    for version, desc, fn in MIGRATIONS:
        if version in applied:
            continue
        fn(engine)
        now = datetime.now(timezone.utc)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO schema_migrations (version, description, applied_at) "
                    "VALUES (:version, :description, :applied_at)"
                ),
                {"version": version, "description": desc, "applied_at": now},
            )
        newly_applied.append(version)
        logger.info("Applied migration %s: %s", version, desc)
    return newly_applied
