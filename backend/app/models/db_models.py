"""SQLAlchemy ORM tables for users, profiles, plans, normalized stops, places, and expenses."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SchemaMigrationORM(Base):
    """Applied database schema migration tracking row."""

    __tablename__ = "schema_migrations"

    version: Mapped[str] = mapped_column(String(64), primary_key=True)
    description: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class UserAccountORM(Base):
    """Authenticated traveler or scoped guest identity."""

    __tablename__ = "user_accounts"

    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    auth_provider: Mapped[str] = mapped_column(String(24), default="guest", nullable=False)
    email: Mapped[str | None] = mapped_column(String(160), index=True, nullable=True)
    display_name: Mapped[str] = mapped_column(String(100), default="Guest", nullable=False)
    origin_city: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    avatar_url: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class TripProfileORM(Base):
    """Persisted traveler profile row scoped to an owner."""

    __tablename__ = "trip_profiles"

    profile_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(64), index=True, default="", nullable=False)
    traveler_email: Mapped[str] = mapped_column(String(160), index=True, default="", nullable=False)
    city_id: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    traveler_name: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    group_type: Mapped[str] = mapped_column(String(24), nullable=False)
    budget_tier: Mapped[str] = mapped_column(String(24), nullable=False)
    parser_mode: Mapped[str] = mapped_column(String(24), default="manual", nullable=False)
    source_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    profile_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class PlaceORM(Base):
    """Database mirror of cleaned/verified places from data/*places.csv."""

    __tablename__ = "places"

    place_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    city: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    subcategory: Mapped[str] = mapped_column(String(48), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    area: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    budget_tier: Mapped[str] = mapped_column(String(24), nullable=False)
    popularity_rank_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), default="low", nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)


class TripPlanORM(Base):
    """Persisted generated itinerary row with ownership, revisions, and optional read-only share token."""

    __tablename__ = "trip_plans"

    plan_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(64), index=True, default="", nullable=False)
    profile_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("trip_profiles.profile_id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    city_id: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    total_estimated_cost_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    share_token: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    history_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    plan_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class PlanDayStopORM(Base):
    """Normalized relational index of stops in a TripPlan for status tracking, locks, and queries."""

    __tablename__ = "plan_stops"

    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    plan_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("trip_plans.plan_id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    day_number: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    place_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    arrival_min: Mapped[int] = mapped_column(Integer, nullable=False)
    departure_min: Mapped[int] = mapped_column(Integer, nullable=False)
    locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)


class ExpenseORM(Base):
    """Persisted in-trip expense row linked to a saved itinerary and owner."""

    __tablename__ = "trip_expenses"

    expense_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(64), index=True, default="", nullable=False)
    plan_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("trip_plans.plan_id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    day_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    category: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    amount_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class SavedPlaceORM(Base):
    """Owner-scoped bookmarked/saved Place entry for trip planning and quick reference."""

    __tablename__ = "saved_places"

    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    city_id: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    place_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
