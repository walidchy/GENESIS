"""Live sessions: a running engine, its controls, its past, and a frame broadcast.

A :class:`Session` owns one :class:`Engine` and advances it at a target tick rate while
*running*. Each batch of ticks ends with one :func:`frame`, offered to every :class:`Viewer`.
A viewer holds one frame: one that reads slowly misses the frames in between and is sent the
latest, so nothing piles up. What a frame says only once, a changed world and the events that
began, is kept for each viewer until it has been sent to that viewer.

**Threads.** Ticks are CPU work, so they run in a worker thread and the event loop stays free
to answer requests. Everything that touches an engine goes through :meth:`Session.run`, which
holds the session's lock: an engine is only ever used by one thread at a time. The lock
belongs to the work, not to whoever asked for it: a caller that is cancelled stops waiting,
but the lock is only released when the thread has finished.

**Honest speed.** The loop owes ``speed`` ticks per second and works at most
:data:`STEP_BUDGET` seconds per frame. When the machine cannot keep up, the run is slower, the
picture stays fluid, and the measured rate is reported in every frame.

**Time travel.** A :class:`Timeline` of keyframes lets a session be branched at any past tick.
The branch is a new session with its own engine; the original is never modified.

**Giving worlds back.** A page deletes its sessions when it is left, but a tab that is closed
or reloaded deletes nothing. The :class:`SessionManager` therefore drops, whenever a session is
added, the ones that were opened only to be watched (``ephemeral``) and that nobody has watched
for :data:`ABANDONED_AFTER` seconds; and when it is full it drops the sessions that have gone
unwatched the longest. A session with a viewer is never dropped.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import time
from collections.abc import Callable, Sequence
from typing import NamedTuple, TypeVar
from uuid import uuid4

from app.simulation.config import EventSpec, SimulationConfig
from app.simulation.engine import Engine
from app.simulation.frame import frame, world_summary
from app.simulation.timeline import Timeline

T = TypeVar("T")

FPS = 30
STEP_BUDGET = 0.7 / FPS  # seconds of stepping per broadcast frame
MIN_SPEED = 1
MAX_SPEED = 480  # ticks per second requested; the achieved rate is measured and reported
DEFAULT_SPEED = 30
MAX_MARKS = 200  # births or deaths located per frame (display only; the metrics count all)
MAX_EVENTS_OWED = 64  # events kept for a viewer that is not reading; older ones are let go
ABANDONED_AFTER = 30.0  # seconds unwatched before a session opened only to be watched is dropped


def _json(value: object) -> str:
    return json.dumps(value, separators=(",", ":"))


class Broadcast(NamedTuple):
    """One frame as it is offered to every viewer, encoded once whoever reads it."""

    frame: str  # the members of the frame's JSON object, without the braces around them
    world: str | None = None  # the world as JSON, when its terrain changed since the last one
    events: Sequence[str] = ()  # the events that began since the last one, each as JSON


class Viewer:
    """What one viewer is still to be sent.

    Frames replace one another, so a viewer that reads slowly skips to the latest. The world
    and the events are said once and not repeated in later frames, so they are kept here until
    this viewer has been sent them: a frame that is skipped takes nothing with it but the
    places of the births and deaths of its ticks, which are only drawn.
    """

    def __init__(self) -> None:
        self._frame: str | None = None
        self._world: str | None = None
        self._events: list[str] = []
        self._waiting = asyncio.Event()

    def offer(self, broadcast: Broadcast) -> None:
        self._frame = broadcast.frame
        if broadcast.world is not None:
            self._world = broadcast.world
        self._events.extend(broadcast.events)
        del self._events[:-MAX_EVENTS_OWED]
        self._waiting.set()

    def forget(self) -> None:
        """Drop what waits: it belongs to a world that is gone."""
        self._frame = self._world = None
        self._events.clear()

    async def next(self) -> str:
        """The next message as JSON text: the latest frame, with what this viewer was not told.

        Waits until a frame is offered. O(size of the message): the parts were encoded when
        the frame was made, and are only joined here.
        """
        while self._frame is None:
            self._waiting.clear()
            await self._waiting.wait()
        frame, world, events = self._frame, self._world, ",".join(self._events)
        self._frame = self._world = None
        self._events.clear()
        said_once = "" if world is None else f',"world":{world}'
        return f'{{"type":"frame","data":{{{frame},"new_events":[{events}]}}{said_once}}}'


class Session:
    """One engine advancing over time, with controls, a timeline and a frame broadcast."""

    def __init__(
        self,
        config: SimulationConfig,
        name: str | None = None,
        engine: Engine | None = None,
        timeline: Timeline | None = None,
        parent: str | None = None,
        ephemeral: bool = False,
    ) -> None:
        self.id = uuid4().hex[:12]
        self.ephemeral = ephemeral  # opened only to be watched: dropped once nobody does
        self._left: float | None = time.monotonic()  # when the last viewer left; None if watched
        self.config = config
        self.name = name or config.name
        self.engine = engine or Engine(config)
        self.timeline = timeline or Timeline(self.engine)
        self.parent = parent
        self.branch_tick = self.engine.tick if parent else None
        self.status = "paused"  # paused | running | stopped
        self.speed = DEFAULT_SPEED
        self.rate = 0.0  # measured ticks per second
        self._births: list[tuple[float, float]] = []
        self._deaths: list[tuple[float, float, int]] = []
        self._sent_world = self.engine.world_version
        self._sent_events = len(self.engine.event_log)
        self._lock = asyncio.Lock()
        self._subscribers: set[Viewer] = set()
        self._task: asyncio.Task | None = None

    async def run(self, work: Callable[[], T]) -> T:
        """Do engine work in a thread while holding the session's lock.

        A thread cannot be interrupted. If the caller is cancelled while the work is running,
        the lock stays held until the thread is done, so the next piece of work can never run
        beside it on the same engine.
        """
        await self._lock.acquire()
        try:
            future = asyncio.get_running_loop().run_in_executor(None, work)
        except BaseException:
            self._lock.release()
            raise
        future.add_done_callback(self._work_done)
        return await asyncio.shield(future)

    def _work_done(self, future: asyncio.Future) -> None:
        self._lock.release()
        if not future.cancelled():
            future.exception()  # read it, so an abandoned failure is not reported as unhandled

    # -- controls -----------------------------------------------------------
    def play(self) -> None:
        if self._closed or (self._ended() and not self.engine.queued_events):
            return
        self.status = "running"
        self._ensure_loop()

    def pause(self) -> None:
        if self.status == "running":
            self.status = "paused"

    async def step_once(self) -> None:
        if self.status != "stopped":
            await self.run(lambda: self._advance(1, float("inf")))
            await self._broadcast()

    def set_speed(self, speed: int) -> None:
        self.speed = max(MIN_SPEED, min(MAX_SPEED, int(speed)))

    async def trigger(self, spec: EventSpec) -> None:
        """Queue an environmental event for the next tick, and say so to the viewers."""
        await self.run(lambda: self.engine.trigger(spec))
        if self.status == "stopped" and not self._closed:
            self.status = "paused"  # an extinct world can be resettled
        if self.status != "running" and self._subscribers:
            # A running world says it in its next frame. A world that stands still sends none
            # by itself: without this one the event would be asked for and nothing would show.
            await self._broadcast()

    async def reset(self, config: SimulationConfig | None = None) -> None:
        await self._halt()
        self.config = config or self.config
        self.name = self.config.name

        def rebuild() -> None:
            self.engine = Engine(self.config)
            self.timeline = Timeline(self.engine)
            self._births, self._deaths = [], []
            self._sent_events = 0

        await self.run(rebuild)
        self.parent = self.branch_tick = None
        self.status = "paused"
        self._sent_world = -1  # viewers need the new terrain
        for viewer in self._subscribers:
            viewer.forget()
        await self._broadcast()

    async def branch(self, tick: int, name: str | None = None) -> Session:
        """A new, paused session that shares this one's past up to ``tick``."""

        def rebuild() -> tuple[Engine, Timeline]:
            engine = self.timeline.rebuild(tick, self.engine.event_log)
            return engine, self.timeline.fork(engine)

        engine, timeline = await self.run(rebuild)
        label = name or f"{self.name} · from tick {tick}"
        return Session(self.config, label, engine, timeline, parent=self.id)

    # -- streaming ----------------------------------------------------------
    def world(self) -> dict:
        return world_summary(self.engine)

    def snapshot(self) -> dict:
        """The world as it is now, for someone who asks once: no event is new to them."""
        return {**self._frame(), "new_events": []}

    def _frame(self) -> dict:
        return {
            **frame(self.engine),
            "status": self.status,
            "rate": round(self.rate, 1),
            "births_at": self._births,
            "deaths_at": self._deaths,
        }

    def summary(self) -> dict:
        m = self.engine.latest
        return {
            "id": self.id,
            "name": self.name,
            "status": self.status,
            "speed": self.speed,
            "rate": round(self.rate, 1),
            "tick": self.engine.tick,
            "population": m["population"],
            "births": m["births"],
            "deaths": m["deaths"],
            "max_generation": m["max_generation"],
            "controller": self.config.organisms.controller,
            "predation": self.config.predation.enabled,
            "parent": self.parent,
            "branch_tick": self.branch_tick,
        }

    @property
    def watched(self) -> bool:
        return bool(self._subscribers)

    def unwatched_for(self, now: float | None = None) -> float:
        """Seconds since the last viewer left, or since creation if there never was one."""
        if self._left is None:
            return 0.0
        return (time.monotonic() if now is None else now) - self._left

    def subscribe(self) -> Viewer:
        """A new viewer, offered every frame from now on."""
        viewer = Viewer()
        self._subscribers.add(viewer)
        self._left = None
        return viewer

    def unsubscribe(self, viewer: Viewer) -> None:
        self._subscribers.discard(viewer)
        if not self._subscribers and self._left is None:
            self._left = time.monotonic()
        # A live session with no viewers should not keep burning CPU; pause it so an abandoned
        # tab stops stepping. The next viewer can resume with play.
        if not self._subscribers and self.status == "running":
            self.pause()

    async def _broadcast(self) -> None:
        self._publish(await self.run(self._encode))

    def _encode(self) -> Broadcast:
        """The next frame, encoded once for all viewers, with what is said only once."""
        members = _json(self._frame())[1:-1]
        self._births, self._deaths = [], []
        events = [_json(event) for event in self.engine.event_log[self._sent_events :]]
        self._sent_events = len(self.engine.event_log)
        world = None
        if self.engine.world_version != self._sent_world:
            self._sent_world = self.engine.world_version
            world = _json(self.world())
        return Broadcast(members, world, events)

    def _publish(self, broadcast: Broadcast) -> None:
        for viewer in self._subscribers:
            viewer.offer(broadcast)

    # -- loop ---------------------------------------------------------------
    _closed = False

    def _ended(self) -> bool:
        engine = self.engine
        extinct = len(engine.population) == 0 and engine.tick > 1 and not engine.queued_events
        limit = engine.config.max_ticks
        return extinct or (limit is not None and engine.tick >= limit)

    def _advance(self, steps: int, budget: float) -> int:
        """Run up to ``steps`` ticks within ``budget`` seconds; returns how many were done."""
        deadline = time.perf_counter() + budget
        done = 0
        while done < steps:
            self.engine.step()
            self.timeline.observe(self.engine)
            self._mark()
            done += 1
            if self._ended():
                self.status = "stopped"
                break
            if time.perf_counter() >= deadline:
                break
        return done

    def _mark(self) -> None:
        for x, y in zip(*self.engine.births_now, strict=True):
            if len(self._births) < MAX_MARKS:
                self._births.append((round(float(x), 1), round(float(y), 1)))
        for x, y, cause in zip(*self.engine.deaths_now, strict=True):
            if len(self._deaths) < MAX_MARKS:
                self._deaths.append((round(float(x), 1), round(float(y), 1), int(cause)))

    def _ensure_loop(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.ensure_future(self._loop())

    async def _loop(self) -> None:
        """Advance the world while it runs, and tell the viewers when it pauses.

        A play that arrives while the pause is being told finds this task alive, so
        :meth:`_ensure_loop` starts no other: the task goes round again itself.
        """
        while self.status == "running":
            await self._advance_while_running()
            self.rate = 0.0
            if self.status == "paused" and self._subscribers:
                # A pause usually lands between two batches, after the last frame went out
                # saying "running". Without this frame a viewer would go on showing a run in
                # progress.
                await self._broadcast()

    async def _advance_while_running(self) -> None:
        clock = asyncio.get_running_loop().time
        last = last_batch = clock()
        owed = 1.0
        while self.status == "running":
            started = clock()
            elapsed, last = started - last, started
            # Never owe more than a quarter second: a stall must not be followed by a sprint.
            owed = min(owed + elapsed * self.speed, 1.0 + self.speed / 4)
            wanted = int(owed)
            if wanted > 0:

                def work(steps: int = wanted) -> tuple[int, Broadcast]:
                    done = self._advance(steps, STEP_BUDGET)
                    return done, self._encode()

                done, broadcast = await self.run(work)
                owed -= done
                finished = clock()
                self.rate += 0.1 * (done / max(finished - last_batch, 1e-3) - self.rate)
                last_batch = finished
                self._publish(broadcast)
            await asyncio.sleep(max(0.002, 1.0 / FPS - (clock() - started)))

    async def _halt(self) -> None:
        self.status = "stopped"
        task, self._task = self._task, None
        if task is not None and not task.done():
            # Let the batch in progress finish: a cancelled await would not stop its thread.
            with contextlib.suppress(asyncio.CancelledError):
                await task

    async def stop(self) -> None:
        self._closed = True
        await self._halt()


class SessionManager:
    """Keeps live sessions by id and shuts them all down on application exit."""

    def __init__(self, limit: int = 32) -> None:
        self._sessions: dict[str, Session] = {}
        self._limit = limit

    def create(self, config: SimulationConfig, name: str | None = None) -> Session:
        return self.add(Session(config, name))

    def add(self, session: Session) -> Session:
        self.sweep()
        if len(self._sessions) >= self._limit:
            self._reclaim()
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

    def sweep(self, now: float | None = None) -> None:
        """Drop the sessions opened only to be watched that nobody watches any more.

        The wait of :data:`ABANDONED_AFTER` seconds covers the moment between a page creating
        its session and opening its stream, and a connection that drops and comes back.
        """
        for session in list(self._sessions.values()):
            if session.ephemeral and session.unwatched_for(now) > ABANDONED_AFTER:
                self._drop(session.id)

    def _reclaim(self) -> None:
        """Drop unwatched sessions, the longest unwatched first, until back under the limit.

        A session with a viewer is kept. One without may be abandoned (its tab was closed
        without a clean delete) or may be a timeline of an open lab that is not on screen, and
        the two cannot be told apart; the one left alone the longest is the likelier to be
        abandoned. Sorting is stable, so sessions that tie go in the order they were made.
        """
        unwatched = [session for session in self._sessions.values() if not session.watched]
        for session in sorted(unwatched, key=Session.unwatched_for, reverse=True):
            if len(self._sessions) < self._limit:
                break
            self._drop(session.id)

    def _drop(self, session_id: str) -> None:
        """Forget a session nobody watches. Marking it stopped lets any lingering loop exit."""
        removed = self._sessions.pop(session_id, None)
        if removed is not None:
            removed.status = "stopped"
            removed._closed = True

    async def shutdown(self) -> None:
        for session in list(self._sessions.values()):
            await session.stop()
        self._sessions.clear()
