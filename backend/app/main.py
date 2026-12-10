"""FastAPI application factory for Raahi with logging, migrations, rate limiting, and CORS."""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config.city_loader import list_city_ids
from app.config.settings import Settings, get_settings
from app.core.logging import configure_logging, get_logger, request_id_ctx
from app.core.rate_limit import SlidingWindowRateLimiter
from app.models.db import create_db_engine, create_session_factory, init_db
from app.routers import (
    assistant,
    auth,
    budget,
    cities,
    demo,
    health,
    plans,
    profiles,
    recommendations,
    safety,
    saved_places,
    transport,
)
from app.services.profile_service import sync_places_to_db

logger = get_logger("main")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure a FastAPI instance with DB migrations, rate limits & logging."""
    configure_logging()
    cfg = settings or get_settings()
    engine = create_db_engine(cfg.database_url)
    session_factory = create_session_factory(engine)
    rate_limiter = SlidingWindowRateLimiter(enabled=cfg.rate_limit_enabled)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        init_db(engine)
        with session_factory() as db:
            for city_id in list_city_ids():
                sync_places_to_db(db, city_id)
        logger.info("Raahi API startup complete (env=%s, cities=%s)", cfg.environment, list_city_ids())
        yield
        engine.dispose()

    app = FastAPI(
        title=cfg.app_name,
        description=cfg.tagline,
        version="0.2.0",
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.rate_limiter = rate_limiter

    @app.middleware("http")
    async def attach_request_id_and_log(request: Request, call_next):
        req_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        token = request_id_ctx.set(req_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            response.headers["X-Request-ID"] = req_id
            logger.info("%s %s -> %s (%.1fms)", request.method, request.url.path, response.status_code, elapsed_ms)
            return response
        except Exception:
            logger.exception("Unhandled error during %s %s", request.method, request.url.path)
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal server error.", "request_id": req_id},
                headers={"X-Request-ID": req_id},
            )
        finally:
            request_id_ctx.reset(token)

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
    app.include_router(assistant.router)
    app.include_router(saved_places.router)
    return app


app = create_app()
