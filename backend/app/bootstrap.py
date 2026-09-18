import os
# Set ML_MODELS_PATH before any app.ml imports resolve FEATURE_STATS_PATH
if "ML_MODELS_PATH" not in os.environ:
    app_dir = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.abspath(os.path.join(app_dir, "..", ".."))
    preferred_bundle_dirs = [
        os.path.join(repo_root, "trained_models"),
        os.path.join(app_dir, "..", "ml_models_dev"),
    ]
    for candidate in preferred_bundle_dirs:
        if os.path.exists(os.path.join(candidate, "metrics.json")):
            os.environ["ML_MODELS_PATH"] = candidate
            break
    else:
        os.environ["ML_MODELS_PATH"] = preferred_bundle_dirs[-1]

from contextlib import asynccontextmanager
from datetime import datetime
from typing import Iterable

import structlog
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.rate_limit import limiter
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.api.v1 import (
    alerts,
    auth,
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
    flora,
)
from app.config import settings
from app.ml.model_manager import model_manager
from app.bootstrap_data import seed_all
from app.database import engine, Base
from app.ml.feature_engineering import FEATURE_STATS_PATH, compute_historical_stats, save_feature_stats
from app.models.transaction import Transaction
from sqlalchemy import select, func
from app.flora.runtime import flora_runtime

logger = structlog.get_logger()
API_PREFIX = "/api/v1"
UPLOADS_DIR = settings.UPLOADS_DIR
SCREENSHOTS_DIR = os.path.join(UPLOADS_DIR, "screenshots")


class StartupCoordinator:
    def __init__(self, uploads_dir: str = UPLOADS_DIR, screenshots_dir: str = SCREENSHOTS_DIR):
        self._uploads_dir = uploads_dir
        self._screenshots_dir = screenshots_dir

    async def initialize(self) -> None:
        os.makedirs(self._uploads_dir, exist_ok=True)
        os.makedirs(self._screenshots_dir, exist_ok=True)
        # Ensure schema exists only for local SQLite/dev workflows.
        if settings.should_create_schema_at_startup:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
        elif settings.should_bootstrap_db:
            logger.info(
                "startup_schema_autocreate_skipped",
                reason="alembic_managed_or_non_sqlite",
                environment=settings.ENVIRONMENT,
            )
        await self._reconcile_stuck_deep_search_jobs()
        os.makedirs(os.environ["ML_MODELS_PATH"], exist_ok=True)
        model_manager.load_all()
        model_manager.validate_critical_readiness()
        if settings.should_seed_demo_data:
            await seed_all()
        if settings.should_seed_techniques:
            try:
                from scripts.seed_techniques import seed as seed_technique_registry
                await seed_technique_registry()
            except Exception as exc:
                logger.warning("technique_registry_seed_failed", error=str(exc))
        flora_runtime.start()
        # Write feature_stats.json after seed data is available
        if not os.path.exists(FEATURE_STATS_PATH):
            try:
                from app.database import AsyncSessionLocal
                async with AsyncSessionLocal() as db:
                    result = await db.execute(select(Transaction.amount))
                    amounts = [r[0] for r in result.fetchall() if r[0] is not None]
                if amounts:
                    import numpy as np
                    stats = {"mean_amount": float(np.mean(amounts)), "std_amount": max(float(np.std(amounts)), 1.0)}
                    save_feature_stats(stats)
                    logger.info("feature_stats_generated", path=FEATURE_STATS_PATH)
            except Exception as e:
                logger.warning("feature_stats_generation_failed", error=str(e))

    async def _reconcile_stuck_deep_search_jobs(self) -> None:
        """Fail out any deep-search jobs left PENDING/RUNNING by a prior process.

        BackgroundTasks runs in-process with no persistence across restarts,
        so a backend restart mid-job would otherwise leave the row (and the
        frontend's poll loop) stuck forever.
        """
        try:
            from datetime import timedelta
            from app.database import AsyncSessionLocal
            from app.models.lead_intelligence import LeadInvestigation, JobStatus

            cutoff = datetime.utcnow() - timedelta(seconds=settings.SPIDERFOOT_MAX_WAIT_SECONDS)
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(LeadInvestigation).where(
                        LeadInvestigation.status.in_([JobStatus.PENDING, JobStatus.RUNNING]),
                        LeadInvestigation.created_at < cutoff,
                    )
                )
                stuck = result.scalars().all()
                for row in stuck:
                    row.status = JobStatus.FAILED
                    row.error_message = "interrupted_by_restart"
                    row.completed = True
                    row.completed_at = datetime.utcnow()
                if stuck:
                    await db.commit()
                    logger.info("deep_search_jobs_reconciled", count=len(stuck))
        except Exception as e:
            logger.warning("deep_search_reconciliation_failed", error=str(e))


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
        training.router,
        intelligence.router,
        leads.router,
        flora.router,
    )


def create_app() -> FastAPI:
    startup = StartupCoordinator()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("fraudsense_startup", version=settings.VERSION, env=settings.ENVIRONMENT)
        await startup.initialize()
        yield
        await flora_runtime.stop()
        logger.info("fraudsense_shutdown")

    app = FastAPI(
        title="FraudSense API",
        description="Production-grade AI fraud detection platform for African financial markets",
        version=settings.VERSION,
        docs_url="/docs" if settings.expose_api_docs else None,
        redoc_url="/redoc" if settings.expose_api_docs else None,
        lifespan=lifespan,
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=settings.trusted_proxy_ips_list)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts_list)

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
    os.makedirs(UPLOADS_DIR, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")

    @app.get("/health")
    async def health():
        from app.ml.drift_detector import drift_detector
        from app.ml.ab_testing import ab_testing
        critical_ready = model_manager.are_critical_models_ready()
        return {
            "status": "healthy" if critical_ready else "degraded",
            "environment": settings.ENVIRONMENT,
            "version": settings.VERSION,
            "models_loaded": model_manager.loaded_at is not None,
            "critical_models_loaded": critical_ready,
            "missing_critical_models": model_manager.get_missing_critical_models(),
            "critical_models_ready": model_manager.get_readiness(),
            "data_drift_ready": drift_detector.is_ready(),
            "ab_testing_enabled": ab_testing.is_enabled(),
        }

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error("unhandled_exception", path=request.url.path, error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error"},
        )

    return app
