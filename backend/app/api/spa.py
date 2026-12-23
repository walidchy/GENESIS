"""Serve the built frontend (``frontend/dist``) from the API process.

Used by the launcher's production mode so the whole application runs on one port. Requests
under ``/api`` are never handled here. Every other path is resolved inside the dist directory;
paths that would escape it (``../``) are rejected, and unknown paths fall back to
``index.html`` so client-side routes such as ``/lab`` work after a page reload.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse


def mount_frontend(app: FastAPI, dist: Path) -> bool:
    """Register the SPA routes when ``dist/index.html`` exists. Returns whether it did."""
    dist = dist.resolve()
    index = dist / "index.html"
    if not index.is_file():
        return False

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="Not Found")
        if full_path:
            candidate = (dist / full_path).resolve()
            if not candidate.is_relative_to(dist):
                raise HTTPException(status_code=404, detail="Not Found")
            if candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return True
