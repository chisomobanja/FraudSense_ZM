import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Iterable

import structlog
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.api.v1 import (
    alerts,
    auth,
    billing,
    cases,
    community,
    dashboard,
    entities,
    intelligence,
    leads,
    models,
    research,
    screenshots,
    training,
    transactions,
    users,
    websocket_routes,
)
from app.config import settings
from app.ml.model_manager import model_manager

logger = structlog.get_logger()
API_PREFIX = "/api/v1"
UPLOADS_DIR = "/app/uploads"
SCREENSHOTS_DIR = os.path.join(UPLOADS_DIR, "screenshots")


class StartupCoordinator:
    def __init__(self, uploads_dir: str = UPLOADS_DIR, screenshots_dir: str = SCREENSHOTS_DIR):
        self._uploads_dir = uploads_dir
        self._screenshots_dir = screenshots_dir

    def initialize(self) -> None:
        os.makedirs(self._uploads_dir, exist_ok=True)
        os.makedirs(self._screenshots_dir, exist_ok=True)
        model_manager.load_all()


def register_routes(app: FastAPI, *, api_prefix: str = API_PREFIX) -> None:
    for router in _versioned_routers():
        app.include_router(router, prefix=api_prefix)
    app.include_router(websocket_routes.router)


def _versioned_routers() -> Iterable:
    return (
        auth.router,
        transactions.router,
        alerts.router,
        cases.router,
        models.router,
        dashboard.router,
        entities.router,
        users.router,
        community.router,
        screenshots.router,
        research.router,
        billing.router,
        training.router,
        intelligence.router,
        leads.router,
    )


def create_app() -> FastAPI:
    startup = StartupCoordinator()

    limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("fraudsense_startup", version=settings.VERSION, env=settings.ENVIRONMENT)
        startup.initialize()
        yield
        logger.info("fraudsense_shutdown")

    app = FastAPI(
        title="FraudSense API",
        description="Production-grade AI fraud detection platform for African financial markets",
        version=settings.VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    @app.middleware("http")
    async def check_model_updates(request: Request, call_next):
        if request.url.path.startswith(API_PREFIX):
            # Throttle check to once every 30 seconds
            now = datetime.utcnow().timestamp()
            last_check = getattr(app.state, "last_model_check", 0)
            if now - last_check > 30:
                model_manager.check_for_updates()
                app.state.last_model_check = now
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_routes(app)
    app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")

    @app.get("/health")
    async def health():
        return {
            "status": "healthy",
            "version": settings.VERSION,
            "models_loaded": model_manager.loaded_at is not None,
        }

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error("unhandled_exception", path=request.url.path, error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error"},
        )

    return app
