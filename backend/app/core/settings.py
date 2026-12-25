"""Application settings loaded from environment variables (prefix ``GENESIS_``).

Values come from, in increasing priority: defaults below, the repository-root ``.env``,
``backend/.env`` and real environment variables. Every variable is documented in
``.env.example``.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Runtime configuration of the API process (not of a simulation)."""

    model_config = SettingsConfigDict(
        env_prefix="GENESIS_",
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "test", "production"] = "development"
    host: str = Field(default="127.0.0.1", description="Bind address; localhost by default.")
    port: int = Field(default=8000, ge=1, le=65535)
    data_dir: Path = Field(default=REPO_ROOT / "data", description="Runtime data directory.")
    database_url: str | None = Field(
        default=None,
        description="SQLAlchemy URL. Defaults to SQLite inside data_dir.",
    )
    auto_migrate: bool = Field(
        default=True, description="Apply Alembic migrations when the API starts."
    )
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:4173",
            "http://localhost:4173",
        ]
    )
    max_live_sessions: int = Field(default=8, ge=1, le=32)
    max_population_hard_limit: int = Field(default=5000, ge=10, le=100_000)
    batch_workers: int = Field(
        default=4, ge=1, le=16, description="Worker processes used by one experiment."
    )
    max_upload_bytes: int = Field(default=64 * 1024 * 1024, ge=1024)
    log_level: str = "INFO"
    frontend_dist: Path | None = Field(
        default=REPO_ROOT / "frontend" / "dist",
        description="Serve the built frontend from this directory when it exists.",
    )

    @field_validator("data_dir", mode="before")
    @classmethod
    def _resolve_data_dir(cls, value: object) -> object:
        if isinstance(value, str | Path) and str(value).strip():
            path = Path(value)
            return path if path.is_absolute() else (BACKEND_DIR / path).resolve()
        return value

    @field_validator("frontend_dist", mode="before")
    @classmethod
    def _resolve_frontend_dist(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None  # empty string disables serving the frontend
        path = Path(value)  # type: ignore[arg-type]
        return path if path.is_absolute() else (BACKEND_DIR / path).resolve()

    @model_validator(mode="after")
    def _default_database(self) -> Settings:
        if self.database_url is None:
            db_path = (self.data_dir / "genesis.db").resolve()
            self.database_url = f"sqlite:///{db_path.as_posix()}"
        return self

    @property
    def snapshot_dir(self) -> Path:
        return self.data_dir / "snapshots"

    @property
    def is_sqlite(self) -> bool:
        return bool(self.database_url and self.database_url.startswith("sqlite"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
