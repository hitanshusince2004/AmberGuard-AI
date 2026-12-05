"""FastAPI dependency providers and public-demo access-control guards."""

import hmac
from typing import Optional

from fastapi import Depends, Header, HTTPException

from app.core.config import Settings, get_settings


def get_app_settings() -> Settings:
    """Provide active application settings."""
    return get_settings()


def _has_valid_admin_token(settings: Settings, admin_token: Optional[str]) -> bool:
    configured = (
        settings.amberguard_demo_write_token.get_secret_value().strip()
        if settings.amberguard_demo_write_token
        else ""
    )
    if not configured or not admin_token:
        return False
    return hmac.compare_digest(admin_token.strip(), configured)


def require_public_demo_write_access(
    x_amberguard_admin_token: Optional[str] = Header(default=None),
    settings: Settings = Depends(get_app_settings),
) -> Settings:
    """Restrict custom uploads and review state mutations when public demo mode is enabled."""
    if settings.amberguard_public_demo_mode and not _has_valid_admin_token(
        settings, x_amberguard_admin_token
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Public demo disables custom file uploads and review modifications to "
                "prevent confidential data exposure. Use the built-in synthetic switchgear "
                "sample package or supply a valid X-AmberGuard-Admin-Token."
            ),
        )
    return settings


def require_public_demo_project_scope(
    project_id: str,
    x_amberguard_admin_token: Optional[str] = Header(default=None),
    settings: Settings = Depends(get_app_settings),
) -> Settings:
    """In public demo mode, scope sample/workflow execution strictly to the synthetic demo project."""
    if (
        settings.amberguard_public_demo_mode
        and not _has_valid_admin_token(settings, x_amberguard_admin_token)
        and project_id.strip() != settings.amberguard_public_demo_project_id
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Public demo mode restricts analysis execution to the built-in synthetic "
                f"project '{settings.amberguard_public_demo_project_id}'."
            ),
        )
    return settings
