"""Live-session resources: create, control and stream simulations.

REST creates and controls sessions; a WebSocket streams the static world once and then every
tick's frame, and accepts the same control commands. The engine itself never touches this
module — it only produces frames the session fans out.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, ValidationError

from app.realtime.sessions import MAX_SPEED, MIN_SPEED, SessionManager
from app.simulation.config import SimulationConfig
from app.simulation.presets import PRESETS, get_preset, list_presets

router = APIRouter(tags=["sessions"])


class CreateSessionRequest(BaseModel):
    preset: str | None = Field(None, description="Slug of a preset to start from.")
    config: dict[str, Any] | None = Field(None, description="Config overrides (nested).")
    name: str | None = None


class ControlRequest(BaseModel):
    action: Literal["play", "pause", "step", "speed", "reset"]
    speed: int | None = Field(None, ge=MIN_SPEED, le=MAX_SPEED)
    preset: str | None = None
    config: dict[str, Any] | None = None


def _manager(request: Request) -> SessionManager:
    return request.app.state.sessions


def _build_config(preset: str | None, overrides: dict | None) -> SimulationConfig:
    if preset is not None and preset not in PRESETS:
        raise HTTPException(status_code=404, detail=f"unknown preset {preset!r}")
    base = get_preset(preset).config if preset else SimulationConfig()
    try:
        return base.with_overrides(overrides) if overrides else base
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc


@router.get("/presets", summary="List experiment presets")
def presets() -> list[dict]:
    return [{"slug": p.slug, "title": p.title, "question": p.question} for p in list_presets()]


@router.post("/sessions", summary="Create a live session", status_code=201)
def create_session(request: Request, body: CreateSessionRequest) -> dict:
    config = _build_config(body.preset, body.config)
    session = _manager(request).create(config, body.name)
    return session.summary()


@router.get("/sessions", summary="List live sessions")
def list_sessions(request: Request) -> list[dict]:
    return _manager(request).list()


def _require(request: Request, session_id: str):
    session = _manager(request).get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    return session


@router.get("/sessions/{session_id}", summary="Session summary and latest metrics")
def get_session(request: Request, session_id: str) -> dict:
    session = _require(request, session_id)
    return {**session.summary(), "metrics": session.engine.latest}


@router.get("/sessions/{session_id}/world", summary="Static world backdrop")
def get_world(request: Request, session_id: str) -> dict:
    return _require(request, session_id).world()


@router.get("/sessions/{session_id}/frame", summary="Latest dynamic frame")
def get_frame(request: Request, session_id: str) -> dict:
    return _require(request, session_id).snapshot()


@router.post("/sessions/{session_id}/control", summary="Control a session")
async def control_session(request: Request, session_id: str, body: ControlRequest) -> dict:
    session = _require(request, session_id)
    await _apply(session, body)
    return session.summary()


@router.delete("/sessions/{session_id}", summary="Remove a session", status_code=204)
async def delete_session(request: Request, session_id: str) -> None:
    if not await _manager(request).remove(session_id):
        raise HTTPException(status_code=404, detail="session not found")


async def _apply(session, body: ControlRequest) -> None:
    if body.action == "play":
        session.play()
    elif body.action == "pause":
        session.pause()
    elif body.action == "step":
        await session.step_once()
    elif body.action == "speed":
        if body.speed is not None:
            session.set_speed(body.speed)
    elif body.action == "reset":
        config = _build_config(body.preset, body.config) if (body.preset or body.config) else None
        await session.reset(config)


@router.websocket("/sessions/{session_id}/stream")
async def stream(websocket: WebSocket, session_id: str) -> None:
    manager: SessionManager = websocket.app.state.sessions
    session = manager.get(session_id)
    if session is None:
        await websocket.close(code=4404)
        return
    await websocket.accept()
    await websocket.send_json({"type": "world", "data": session.world()})
    await websocket.send_json({"type": "frame", "data": session.snapshot()})
    queue = session.subscribe()

    async def send_frames() -> None:
        while True:
            payload = await queue.get()
            await websocket.send_json({"type": "frame", "data": payload})

    async def read_commands() -> None:
        while True:
            message = await websocket.receive_json()
            with contextlib.suppress(ValidationError):
                await _apply(session, ControlRequest.model_validate(message))

    sender = asyncio.ensure_future(send_frames())
    reader = asyncio.ensure_future(read_commands())
    try:
        await asyncio.wait({sender, reader}, return_when=asyncio.FIRST_COMPLETED)
    except WebSocketDisconnect:
        pass
    finally:
        sender.cancel()
        reader.cancel()
        session.unsubscribe(queue)
