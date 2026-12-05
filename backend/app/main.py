"""FastAPI application entrypoint for AmberGuard AI (Phase 1 Foundation)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes.bid_intelligence import router as bid_intelligence_router
from app.api.routes.decision import router as decision_router
from app.api.routes.documents import router as documents_router
from app.api.routes.health import router as health_router
from app.api.routes.schedule_risk import router as schedule_risk_router
from app.api.routes.technical_compliance import router as technical_compliance_router
from app.core.config import Settings, get_settings
from app.core.database import init_database


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Create configured FastAPI app instance."""
    settings = custom_settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        settings.resolved_upload_dir.mkdir(parents=True, exist_ok=True)
        init_database(settings.resolved_sqlite_path)
        yield

    app = FastAPI(
        title="AmberGuard AI API",
        description="Evidence-backed procurement intelligence foundation (Phase 1).",
        version=__version__,
        lifespan=lifespan,
    )

    if custom_settings is not None:
        from app.api.deps import get_app_settings

        app.dependency_overrides[get_app_settings] = lambda: custom_settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Accept", "X-AmberGuard-Admin-Token"],
    )

    app.include_router(health_router)
    app.include_router(documents_router)
    app.include_router(bid_intelligence_router)
    app.include_router(technical_compliance_router)
    app.include_router(schedule_risk_router)
    app.include_router(decision_router)
    return app


app = create_app()
