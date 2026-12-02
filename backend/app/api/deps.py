"""FastAPI dependency providers."""

from app.core.config import Settings, get_settings


def get_app_settings() -> Settings:
    """Provide active application settings."""
    return get_settings()
