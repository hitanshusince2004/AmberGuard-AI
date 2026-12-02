"""Shared pytest fixtures for isolated SQLite and upload directory testing."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """Provide isolated test settings backed by pytest tmp_path."""
    return Settings(
        amberguard_env="test",
        amberguard_sqlite_path=tmp_path / "test_amberguard.db",
        amberguard_upload_dir=tmp_path / "uploads",
        amberguard_max_upload_mb=2,
        amberguard_allowed_extensions=".pdf,.xlsx,.csv,.json",
    )


@pytest.fixture
def client(test_settings: Settings) -> TestClient:
    """Create a FastAPI TestClient with lifespan initialization."""
    app = create_app(custom_settings=test_settings)
    with TestClient(app) as tc:
        yield tc
