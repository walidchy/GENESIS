"""Live-session resources: create, control, inspect, rewind and stream simulations.

REST creates and controls sessions and reads their past; a WebSocket streams the static world
once and then every frame, and accepts the same control commands. Engines are only touched
through :meth:`Session.run`, which keeps each one on a single thread at a time.

**The pace of the stream.** A program that reads its socket slowly holds the server back by
itself, and is sent the latest frame when it reads again. A browser is different: it takes
everything off the socket whether or not the page keeps up, so the frames a slow page has not
reached wait inside the browser and the page shows a world further and further in the past. A
viewer that connects with ``?paced=true`` is therefore sent a frame only when it asks for one,
by sending :data:`NEXT` once it has dealt with the last.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Query, Request, Response, WebSocket
from fastapi import Path as PathParam
from pydantic import BaseModel, Field, ValidationError

from app.analytics.history import metric_series, species_tree
from app.analytics.inspect import inspect_organism
from app.api.errors import GenesisError, NotFoundError, PayloadTooLargeError
from app.realtime.sessions import MAX_SPEED, MIN_SPEED, Session, SessionManager, Viewer
from app.simulation import snapshot
from app.simulation.config import EventSpec, SimulationConfig
from app.simulation.presets import PRESETS, get_preset, list_presets

router = APIRouter(tags=["sessions"])

NEXT = "next"  # what a viewer that sets its own pace sends when it is ready for another frame


class CreateSessionRequest(BaseModel):
    preset: str | None = Field(None, description="Slug of a preset to start from.")
    config: dict[str, Any] | None = Field(None, description="Config overrides (nested).")
    name: str | None = Field(None, max_length=120)
    ephemeral: bool = Field(
        False,
        description="Opened only to be watched: dropped once nobody has watched it for a while.",
    )


class ControlRequest(BaseModel):
    action: Literal["play", "pause", "step", "speed", "reset"]
    speed: int | None = Field(None, ge=MIN_SPEED, le=MAX_SPEED)
    preset: str | None = None
    config: dict[str, Any] | None = None


class BranchRequest(BaseModel):
    tick: int = Field(ge=0, description="Past tick from which the new timeline departs.")
    name: str | None = Field(None, max_length=120)
    event: EventSpec | None = Field(None, description="An event to start the branch with.")


def _manager(request: Request) -> SessionManager:
    return request.app.state.sessions


def _error_details(exc: ValidationError) -> list[dict]:
    return exc.errors(include_url=False, include_context=False, include_input=False)


def _build_config(request: Request, preset: str | None, overrides: dict | None) -> SimulationConfig:
    if preset is not None and preset not in PRESETS:
        raise HTTPException(status_code=404, detail=f"unknown preset {preset!r}")
    base = get_preset(preset).config if preset else SimulationConfig()
    try:
        config = base.with_overrides(overrides) if overrides else base
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=_error_details(exc)) from exc
    _check_limits(request, config)
    return config


def _check_limits(request: Request, config: SimulationConfig) -> None:
    limit = request.app.state.settings.max_population_hard_limit
    if config.organisms.max_population > limit:
        raise HTTPException(
            status_code=422, detail=f"max_population is limited to {limit} on this server"
        )


def _require(request: Request, session_id: str) -> Session:
    session = _manager(request).get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    return session


@router.get("/presets", summary="List experiment presets")
def presets() -> list[dict]:
    return [{"slug": p.slug, "title": p.title, "question": p.question} for p in list_presets()]


@router.post("/sessions", summary="Create a live session", status_code=201)
async def create_session(request: Request, body: CreateSessionRequest) -> dict:
    config = _build_config(request, body.preset, body.config)
    session = await asyncio.to_thread(lambda: Session(config, body.name, ephemeral=body.ephemeral))
    return _manager(request).add(session).summary()


@router.post("/sessions/restore", summary="Open a saved snapshot", status_code=201)
async def restore_session(request: Request) -> dict:
    limit = request.app.state.settings.max_upload_bytes
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > limit:
            raise PayloadTooLargeError(f"snapshots are limited to {limit} bytes")
    try:
        header = await asyncio.to_thread(snapshot.read_header, bytes(data))
        _check_limits(request, SimulationConfig.model_validate(header["config"]))
        engine = await asyncio.to_thread(snapshot.load, bytes(data))
    except (snapshot.SnapshotError, ValidationError, KeyError) as exc:
        raise GenesisError(f"This file cannot be opened: {exc}") from exc
    session = await asyncio.to_thread(Session, engine.config, None, engine)
    return _manager(request).add(session).summary()


@router.get("/sessions", summary="List live sessions")
async def list_sessions(request: Request) -> list[dict]:
    return _manager(request).list()


@router.get("/sessions/{session_id}", summary="Session summary and latest metrics")
async def get_session(request: Request, session_id: str) -> dict:
    session = _require(request, session_id)
    return {**session.summary(), "metrics": session.engine.latest}


@router.get("/sessions/{session_id}/config", summary="Full configuration of a session")
async def get_config(request: Request, session_id: str) -> dict:
    return _require(request, session_id).config.model_dump(mode="json")


@router.get("/sessions/{session_id}/world", summary="Static world backdrop")
async def get_world(request: Request, session_id: str) -> dict:
    session = _require(request, session_id)
    return await session.run(session.world)


@router.get("/sessions/{session_id}/frame", summary="Latest dynamic frame")
async def get_frame(request: Request, session_id: str) -> dict:
    session = _require(request, session_id)
    return await session.run(session.snapshot)


@router.get("/sessions/{session_id}/timeline", summary="Metric history, events and keyframes")
async def get_timeline(
    request: Request, session_id: str, points: Annotated[int, Query(ge=2, le=2000)] = 400
) -> dict:
    session = _require(request, session_id)

    def read() -> dict:
        return {
            "tick": session.engine.tick,
            "origin": session.timeline.origin,
            "keyframes": session.timeline.ticks,
            "parent": session.parent,
            "branch_tick": session.branch_tick,
            "series": metric_series(session.engine.history, points),
            "events": session.engine.event_log[-500:],
        }

    return await session.run(read)


@router.get("/sessions/{session_id}/species", summary="The tree of simulated species")
async def get_species(request: Request, session_id: str) -> dict:
    session = _require(request, session_id)

    def read() -> dict:
        tracker = session.engine.species
        return {
            "tick": session.engine.tick,
            "total": len(tracker.species),
            "living": len(tracker.living),
            "species": species_tree(session.engine),
        }

    return await session.run(read)


@router.get("/sessions/{session_id}/organisms/{organism_id}", summary="Inspect one organism")
async def get_organism(
    request: Request, session_id: str, organism_id: Annotated[int, PathParam(ge=0)]
) -> dict:
    session = _require(request, session_id)
    try:
        return await session.run(lambda: inspect_organism(session.engine, organism_id))
    except KeyError as exc:
        raise NotFoundError(f"no organism {organism_id} ever lived in this session") from exc


@router.post("/sessions/{session_id}/control", summary="Control a session")
async def control_session(request: Request, session_id: str, body: ControlRequest) -> dict:
    session = _require(request, session_id)
    config = None
    if body.action == "reset" and (body.preset or body.config):
        config = _build_config(request, body.preset, body.config)
    await _apply(session, body, config)
    return session.summary()


@router.post("/sessions/{session_id}/events", summary="Trigger an environmental event")
async def trigger_event(request: Request, session_id: str, body: EventSpec) -> dict:
    session = _require(request, session_id)
    await session.trigger(body)
    return session.summary()


@router.post("/sessions/{session_id}/branch", summary="Branch from a past tick", status_code=201)
async def branch_session(request: Request, session_id: str, body: BranchRequest) -> dict:
    session = _require(request, session_id)
    if not session.timeline.origin <= body.tick <= session.engine.tick:
        raise GenesisError(
            f"tick must lie between {session.timeline.origin} and {session.engine.tick}"
        )
    branch = await session.branch(body.tick, body.name)
    if body.event is not None:
        await branch.trigger(body.event)
    return _manager(request).add(branch).summary()


@router.get("/sessions/{session_id}/snapshot", summary="Download the exact current state")
async def download_snapshot(request: Request, session_id: str) -> Response:
    session = _require(request, session_id)
    data = await session.run(lambda: snapshot.save(session.engine, compress=True))
    filename = f"genesis-{session.id}-tick-{session.engine.tick}.npz"
    return Response(
        data,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/sessions/{session_id}/keep", summary="Keep a session opened only to be watched")
async def keep_session(request: Request, session_id: str) -> dict:
    """Make a watched-only session an ordinary one, for the page that carries on with it.

    The home page hands its world to the lab this way: from then on the world is no longer
    dropped for being unwatched, and the lab removes it like any world it opened itself.
    """
    session = _require(request, session_id)
    session.ephemeral = False
    return session.summary()


@router.delete("/sessions/{session_id}", summary="Remove a session", status_code=204)
async def delete_session(request: Request, session_id: str) -> None:
    if not await _manager(request).remove(session_id):
        raise HTTPException(status_code=404, detail="session not found")


async def _apply(
    session: Session, body: ControlRequest, config: SimulationConfig | None = None
) -> None:
    if body.action == "play":
        session.play()
    elif body.action == "pause":
        session.pause()
    elif body.action == "step":
        await session.step_once()
    elif body.action == "speed" and body.speed is not None:
        session.set_speed(body.speed)
    elif body.action == "reset":
        await session.reset(config)


def _trusted_origin(websocket: WebSocket) -> bool:
    """Whether the page opening this socket may do so.

    Browsers do not apply CORS to WebSockets, so without this check any website the user visits
    could drive the simulations on their machine. Clients that are not browsers send no Origin.
    """
    origin = websocket.headers.get("origin")
    if origin is None:
        return True
    same_host = urlsplit(origin).netloc == websocket.headers.get("host")
    return same_host or origin in websocket.app.state.settings.cors_origins


@router.websocket("/sessions/{session_id}/stream")
async def stream(websocket: WebSocket, session_id: str, paced: bool = False) -> None:
    if not _trusted_origin(websocket):
        await websocket.close(code=4403)
        return
    manager: SessionManager = websocket.app.state.sessions
    session = manager.get(session_id)
    if session is None:
        await websocket.close(code=4404)
        return
    await websocket.accept()
    viewer = session.subscribe()
    # Set each time a viewer that sets its own pace asks for a frame. The frame sent on
    # arrival is the first it has to answer.
    asked = asyncio.Event() if paced else None
    try:
        await websocket.send_json({"type": "world", "data": await session.run(session.world)})
        await websocket.send_json({"type": "frame", "data": await session.run(session.snapshot)})
        sender = asyncio.ensure_future(_send_frames(websocket, viewer, asked))
        reader = asyncio.ensure_future(_read_commands(websocket, session, asked))
        try:
            await asyncio.wait({sender, reader}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in (sender, reader):
                task.cancel()
            # Shielded: if this handler is cancelled while it waits, it must see its own
            # cancellation, not the bare one of the two tasks it has just cancelled.
            await asyncio.shield(asyncio.gather(sender, reader, return_exceptions=True))
    finally:
        session.unsubscribe(viewer)


async def _send_frames(websocket: WebSocket, viewer: Viewer, asked: asyncio.Event | None) -> None:
    """Send frames as they are made, or one each time a viewer that sets its own pace asks.

    However often such a viewer asks while it waits, it is owed one frame: the latest.
    """
    while True:
        if asked is not None:
            await asked.wait()
        message = await viewer.next()
        if asked is not None:
            asked.clear()
        await websocket.send_text(message)


async def _read_commands(
    websocket: WebSocket, session: Session, asked: asyncio.Event | None
) -> None:
    """Apply commands until the viewer leaves. Malformed messages are ignored."""
    while True:
        text = await websocket.receive_text()
        if text == NEXT:
            if asked is not None:
                asked.set()
            continue
        with contextlib.suppress(ValidationError):
            command = ControlRequest.model_validate_json(text)
            if command.action != "reset":  # a reset needs the checks of the REST route
                await _apply(session, command)
