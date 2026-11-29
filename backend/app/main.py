"""FastAPI application factory for Raahi."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.city_loader import list_city_ids
from app.config.settings import Settings, get_settings
from app.models.db import create_db_engine, create_session_factory, init_db
from app.routers import auth, budget, cities, demo, health, plans, profiles, recommendations, safety, transport
from app.services.profile_service import sync_places_to_db


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure a FastAPI instance with SQLite state & city data synced."""
    cfg = settings or get_settings()
    engine = create_db_engine(cfg.database_url)
    session_factory = create_session_factory(engine)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        init_db(engine)
        with session_factory() as db:
            for city_id in list_city_ids():
                sync_places_to_db(db, city_id)
        yield
        engine.dispose()

    app = FastAPI(
        title=cfg.app_name,
        description=cfg.tagline,
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.engine = engine
    app.state.session_factory = session_factory

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_origin_regex=cfg.cors_origin_regex or None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/", tags=["health"])
    def root_status() -> dict[str, str]:
        return {
            "status": "ok",
            "app": cfg.app_name,
            "tagline": cfg.tagline,
            "health": "/api/health",
            "docs": "/docs",
        }

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(cities.router)
    app.include_router(profiles.router)
    app.include_router(recommendations.router)
    app.include_router(plans.router)
    app.include_router(transport.router)
    app.include_router(budget.router)
    app.include_router(safety.router)
    app.include_router(demo.router)
    return app


app = create_app()
