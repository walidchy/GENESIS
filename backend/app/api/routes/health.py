"""Health endpoint used by the launcher, the frontend status badge and CI."""

from __future__ import annotations

import platform
from datetime import UTC, datetime

import numpy as np
from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.version import ENGINE_VERSION, __version__

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    engine_version: str
    environment: str
    python: str
    numpy: str
    time: datetime


@router.get("/health", response_model=HealthResponse, summary="Service health")
def health(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    return HealthResponse(
        status="ok",
        service="genesis",
        version=__version__,
        engine_version=ENGINE_VERSION,
        environment=settings.environment,
        python=platform.python_version(),
        numpy=np.__version__,
        time=datetime.now(UTC),
    )
