"""FastAPI application factory.

Run locally with::

    python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import register_error_handlers
from app.api.routes import health
from app.core.logging import configure_logging
from app.core.settings import Settings, get_settings
from app.version import __version__

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build a configured application. Tests pass their own ``Settings``."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="GENESIS API",
        version=__version__,
        description=(
            "Artificial life, intelligence and evolution simulator. "
            "REST resources for experiments and runs; WebSockets for live frames."
        ),
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )
    register_error_handlers(app)
    app.include_router(health.router, prefix=API_PREFIX)
    return app


app = create_app()
