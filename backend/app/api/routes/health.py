"""Health endpoint used by the launcher, the frontend status badge and CI."""

from __future__ import annotations

import platform
from datetime import UTC, datetime
from typing import Literal

import numpy as np
from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.version import ENGINE_VERSION, __version__

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    engine_version: str
    environment: str
    database: Literal["ok", "unavailable"]
    database_backend: str
    python: str
    numpy: str
    time: datetime


@router.get("/health", response_model=HealthResponse, summary="Service health")
def health(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    database = getattr(request.app.state, "db", None)
    db_ok = bool(database is not None and database.ping())
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service="genesis",
        version=__version__,
        engine_version=ENGINE_VERSION,
        environment=settings.environment,
        database="ok" if db_ok else "unavailable",
        database_backend="sqlite" if settings.is_sqlite else "postgresql",
        python=platform.python_version(),
        numpy=np.__version__,
        time=datetime.now(UTC),
    )
