"""FastAPI application factory.

Run locally with::

    python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import register_error_handlers
from app.api.jobs import ExperimentJobs
from app.api.routes import experiments, health, sessions
from app.api.spa import mount_frontend
from app.core.buildinfo import git_commit, source_modified
from app.core.eventloop import quiet_closed_connections
from app.core.logging import configure_logging
from app.core.settings import Settings, get_settings
from app.persistence.db import Database
from app.persistence.experiments import ExperimentStore
from app.realtime.sessions import SessionManager
from app.version import __version__

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build a configured application. Tests pass their own ``Settings``."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        assert settings.database_url is not None
        database = Database(settings.database_url)
        if settings.auto_migrate:
            database.migrate()
        app.state.db = database
        app.state.sessions = SessionManager(settings.max_live_sessions)
        store = ExperimentStore(database)
        store.interrupt_unfinished()
        app.state.experiments = ExperimentJobs(
            store, settings.batch_workers, git_commit(), source_modified()
        )
        restore_handler = quiet_closed_connections(asyncio.get_running_loop())
        try:
            yield
        finally:
            restore_handler()
            await app.state.sessions.shutdown()
            app.state.experiments.shutdown()
            database.dispose()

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
        lifespan=lifespan,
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
    app.include_router(sessions.router, prefix=API_PREFIX)
    app.include_router(experiments.router, prefix=API_PREFIX)
    # Must be registered last: its catch-all route would otherwise shadow API routes.
    if settings.frontend_dist is not None:
        mount_frontend(app, settings.frontend_dist)
    return app


app = create_app()
