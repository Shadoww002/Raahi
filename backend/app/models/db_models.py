"""SQLAlchemy ORM tables for persisted traveler profiles, plans, places, and expenses."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TripProfileORM(Base):
    """Persisted traveler profile row."""

    __tablename__ = "trip_profiles"

    profile_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    city_id: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    traveler_name: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    group_type: Mapped[str] = mapped_column(String(24), nullable=False)
    budget_tier: Mapped[str] = mapped_column(String(24), nullable=False)
    parser_mode: Mapped[str] = mapped_column(String(24), default="manual", nullable=False)
    source_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    profile_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class PlaceORM(Base):
    """SQLite mirror of validated places from data/places.csv."""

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
    """Persisted generated itinerary row."""

    __tablename__ = "trip_plans"

    plan_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    profile_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    city_id: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    total_estimated_cost_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    plan_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ExpenseORM(Base):
    """Persisted in-trip expense row linked to a saved itinerary."""

    __tablename__ = "trip_expenses"

    expense_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    plan_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    day_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    category: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    amount_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
