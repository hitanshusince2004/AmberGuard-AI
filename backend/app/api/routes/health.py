"""Health check endpoint with zero secret exposure."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app import __version__
from app.api.deps import get_app_settings
from app.core.config import Settings
from app.core.database import check_database_health

router = APIRouter(tags=["health"])


@router.get("/health")
@router.get("/api/v1/health")
def health_check(settings: Settings = Depends(get_app_settings)) -> dict[str, object]:
    """Return service health, storage readiness, and safe upload limits."""
    db_ok = check_database_health(settings.resolved_sqlite_path)
    upload_dir = settings.resolved_upload_dir
    upload_dir.mkdir(parents=True, exist_ok=True)
    storage_ok = upload_dir.exists() and upload_dir.is_dir()

    overall_status = "ok" if (db_ok and storage_ok) else "degraded"
    llm_configured = bool(
        settings.openai_api_key and settings.openai_api_key.get_secret_value().strip()
    )
    return {
        "status": overall_status,
        "service": "amberguard-ai",
        "phase": "phase-1-foundation",
        "version": __version__,
        "environment": settings.amberguard_env,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "public_demo_mode": settings.amberguard_public_demo_mode,
        "write_access_restricted": settings.amberguard_public_demo_mode,
        "allowed_demo_project_id": (
            settings.amberguard_public_demo_project_id
            if settings.amberguard_public_demo_mode
            else None
        ),
        "extraction_mode": (
            "openai_optional_enabled" if llm_configured else "deterministic_structural"
        ),
        "llm_enabled": llm_configured,
        "checks": {
            "database": "ok" if db_ok else "error",
            "upload_storage": "ok" if storage_ok else "error",
        },
        "limits": {
            "max_upload_bytes": settings.max_upload_bytes,
            "allowed_extensions": sorted(settings.allowed_extensions_set),
        },
    }
