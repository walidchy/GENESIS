"""Live sessions: a running engine, its controls, and a frame broadcast.

A :class:`Session` owns one :class:`Engine` and advances it on a background task at a target
tick rate while *running*. Each tick's :func:`frame` is broadcast to every subscribed viewer
through a one-slot queue, so a slow viewer only ever misses intermediate frames and always
receives the latest — latest-frame backpressure, never an unbounded backlog.

Control follows the Command pattern: ``play``, ``pause``, ``step`` (one tick while paused),
``speed`` and ``reset`` (rebuild from the same or a new config). The :class:`SessionManager`
keeps sessions by id and shuts their loops down cleanly.
"""

from __future__ import annotations

import asyncio
import contextlib
from uuid import uuid4

from app.simulation.config import SimulationConfig
from app.simulation.engine import Engine
from app.simulation.frame import frame, world_summary

FPS = 30
MIN_SPEED = 1
MAX_SPEED = 240  # ticks per second; keeps per-frame stepping light enough for the event loop
DEFAULT_SPEED = 30


class Session:
    """One engine advancing over time, with controls and a frame broadcast."""

    def __init__(self, config: SimulationConfig, name: str | None = None) -> None:
        self.id = uuid4().hex[:12]
        self.config = config
        self.name = name or config.name
        self.engine = Engine(config)
        self.status = "paused"  # paused | running | stopped
        self.speed = DEFAULT_SPEED
        self._subscribers: set[asyncio.Queue] = set()
        self._task: asyncio.Task | None = None

    # -- controls -----------------------------------------------------------
    def play(self) -> None:
        if self.status == "stopped":
            return
        self.status = "running"
        self._ensure_loop()

    def pause(self) -> None:
        if self.status == "running":
            self.status = "paused"

    async def step_once(self) -> None:
        if self.status != "stopped":
            self.engine.step()
            self._check_end()
            await self._broadcast()

    def set_speed(self, speed: int) -> None:
        self.speed = max(MIN_SPEED, min(MAX_SPEED, int(speed)))

    async def reset(self, config: SimulationConfig | None = None) -> None:
        await self.stop()
        self.config = config or self.config
        self.name = self.config.name
        self.engine = Engine(self.config)
        self.status = "paused"
        await self._broadcast()

    # -- streaming ----------------------------------------------------------
    def world(self) -> dict:
        return world_summary(self.engine)

    def snapshot(self) -> dict:
        return frame(self.engine)

    def summary(self) -> dict:
        m = self.engine.latest
        return {
            "id": self.id,
            "name": self.name,
            "status": self.status,
            "speed": self.speed,
            "tick": self.engine.tick,
            "population": m["population"],
            "births": m["births"],
            "deaths": m["deaths"],
            "max_generation": m["max_generation"],
            "controller": self.config.organisms.controller,
        }

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=1)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._subscribers.discard(queue)
        # A live session with no viewers should not keep burning CPU; pause it so an abandoned
        # tab stops stepping. The next viewer can resume with play.
        if not self._subscribers and self.status == "running":
            self.pause()

    async def _broadcast(self) -> None:
        payload = frame(self.engine)
        for queue in list(self._subscribers):
            if queue.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
            with contextlib.suppress(asyncio.QueueFull):
                queue.put_nowait(payload)

    # -- loop ---------------------------------------------------------------
    def _check_end(self) -> None:
        engine = self.engine
        extinct = len(engine.population) == 0 and engine.tick > 1
        capped = engine.config.max_ticks is not None and engine.tick >= engine.config.max_ticks
        if extinct or capped:
            self.status = "stopped"

    def _ensure_loop(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.ensure_future(self._loop())

    async def _loop(self) -> None:
        loop = asyncio.get_event_loop()
        while self.status == "running":
            started = loop.time()
            steps = max(1, round(self.speed / FPS))
            for _ in range(steps):
                self.engine.step()
                self._check_end()
                if self.status == "stopped":
                    break
            await self._broadcast()
            if self.status == "stopped":
                break
            await asyncio.sleep(max(0.0, 1.0 / FPS - (loop.time() - started)))

    async def stop(self) -> None:
        self.status = "stopped"
        task, self._task = self._task, None
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


class SessionManager:
    """Keeps live sessions by id and shuts them all down on application exit."""

    def __init__(self, limit: int = 32) -> None:
        self._sessions: dict[str, Session] = {}
        self._limit = limit

    def create(self, config: SimulationConfig, name: str | None = None) -> Session:
        if len(self._sessions) >= self._limit:
            self._reclaim()
        session = Session(config, name)
        self._sessions[session.id] = session
        return session

    def get(self, session_id: str) -> Session | None:
        return self._sessions.get(session_id)

    def list(self) -> list[dict]:
        return [session.summary() for session in self._sessions.values()]

    async def remove(self, session_id: str) -> bool:
        session = self._sessions.pop(session_id, None)
        if session is None:
            return False
        await session.stop()
        return True

    def _reclaim(self) -> None:
        """Drop idle sessions (no viewers) oldest-first until back under the limit.

        Sessions keyed in insertion order, so iteration visits the oldest first. A session with
        subscribers is kept; one without is abandoned (its viewer closed the tab without a clean
        delete) and safe to remove. Marking it stopped lets any lingering loop exit.
        """
        for sid, session in list(self._sessions.items()):
            if len(self._sessions) < self._limit:
                break
            if not session._subscribers:
                removed = self._sessions.pop(sid, None)
                if removed is not None:
                    removed.status = "stopped"

    async def shutdown(self) -> None:
        for session in list(self._sessions.values()):
            await session.stop()
        self._sessions.clear()
