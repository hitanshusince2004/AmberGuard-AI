"""Application configuration loaded via environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    """Typed application settings with strict path and secret hygiene."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    amberguard_env: str = Field(default="development")
    amberguard_api_host: str = Field(default="127.0.0.1")
    amberguard_api_port: int = Field(default=8000, ge=1, le=65535)
    amberguard_sqlite_path: Path = Field(default=Path("./data/amberguard.db"))
    amberguard_upload_dir: Path = Field(default=Path("./data/uploads"))
    amberguard_data_dir: Optional[Path] = Field(default=None)
    amberguard_max_upload_mb: int = Field(default=25, ge=1, le=100)
    amberguard_allowed_extensions: str = Field(default=".pdf,.xlsx,.csv,.json")
    amberguard_cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173"
    )
    amberguard_public_demo_mode: bool = Field(default=False)
    amberguard_public_demo_project_id: str = Field(default="dc-ph2-swg-2026")
    amberguard_demo_write_token: Optional[SecretStr] = Field(default=None)

    # Optional future LLM keys kept strictly wrapped in SecretStr and never exposed.
    openai_api_key: Optional[SecretStr] = Field(default=None)
    gemini_api_key: Optional[SecretStr] = Field(default=None)
    anthropic_api_key: Optional[SecretStr] = Field(default=None)

    @property
    def max_upload_bytes(self) -> int:
        return self.amberguard_max_upload_mb * 1024 * 1024

    @property
    def allowed_extensions_set(self) -> set[str]:
        return {
            ext.strip().lower()
            for ext in self.amberguard_allowed_extensions.split(",")
            if ext.strip()
        }

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.amberguard_cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def resolved_sqlite_path(self) -> Path:
        if self.amberguard_sqlite_path.is_absolute():
            return self.amberguard_sqlite_path
        return (BACKEND_ROOT / self.amberguard_sqlite_path).resolve()

    @property
    def resolved_upload_dir(self) -> Path:
        if self.amberguard_upload_dir.is_absolute():
            return self.amberguard_upload_dir
        return (BACKEND_ROOT / self.amberguard_upload_dir).resolve()

    @property
    def resolved_data_dir(self) -> Path:
        if self.amberguard_data_dir is not None:
            if self.amberguard_data_dir.is_absolute():
                return self.amberguard_data_dir
            return (BACKEND_ROOT / self.amberguard_data_dir).resolve()
        for candidate in (REPO_ROOT / "data", BACKEND_ROOT / "data"):
            if candidate.exists():
                return candidate
        return (REPO_ROOT / "data").resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
