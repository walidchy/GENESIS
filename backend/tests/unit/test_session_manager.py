"""SessionManager reclaim and viewer-driven auto-pause.

These guard the lifecycle rules that keep abandoned viewer sessions from pinning the CPU or
accumulating without bound: a running session pauses when its last viewer leaves, and creating
over the limit reclaims idle (unsubscribed) sessions oldest-first.
"""

from __future__ import annotations

import asyncio
import json
import threading

import pytest

from app.realtime.sessions import Session, SessionManager
from app.simulation.presets import get_preset


def _config():
    return get_preset("first-life").config


def test_unsubscribe_pauses_session_with_no_viewers() -> None:
    session = Session(_config())
    session.status = "running"
    queue = session.subscribe()
    session.unsubscribe(queue)
    assert session.status == "paused"
    assert not session._subscribers


def test_unsubscribe_keeps_running_while_other_viewers_remain() -> None:
    session = Session(_config())
    session.status = "running"
    first = session.subscribe()
    session.subscribe()  # a second viewer stays connected
    session.unsubscribe(first)
    assert session.status == "running"


def test_reclaim_drops_oldest_idle_session_over_limit() -> None:
    manager = SessionManager(limit=2)
    oldest = manager.create(_config())
    manager.create(_config())
    manager.create(_config())  # over the limit: reclaims the oldest idle session
    assert len(manager._sessions) <= 2
    assert manager.get(oldest.id) is None


def test_reclaim_keeps_subscribed_sessions() -> None:
    manager = SessionManager(limit=1)
    watched = manager.create(_config())
    watched.subscribe()  # a live viewer protects it from reclaim
    manager.create(_config())
    assert manager.get(watched.id) is not None


def test_cancelled_work_keeps_the_engine_until_its_thread_is_done() -> None:
    """Two threads must never use one engine, even when the first caller stopped waiting."""

    async def scenario() -> list[str]:
        session = Session(_config())
        started, release = threading.Event(), threading.Event()
        order: list[str] = []

        def slow() -> None:
            started.set()
            release.wait(10)
            order.append("first finished")

        first = asyncio.ensure_future(session.run(slow))
        await asyncio.to_thread(started.wait, 10)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first

        second = asyncio.ensure_future(session.run(lambda: order.append("second ran")))
        await asyncio.sleep(0.05)
        assert order == []  # the first thread is still working: the second must wait
        release.set()
        await second
        return order

    assert asyncio.run(scenario()) == ["first finished", "second ran"]


def test_work_that_fails_releases_the_engine_and_reports_the_error() -> None:
    async def scenario() -> int:
        session = Session(_config())

        def broken() -> None:
            raise RuntimeError("boom")

        with pytest.raises(RuntimeError, match="boom"):
            await session.run(broken)
        return await session.run(lambda: 7)

    assert asyncio.run(scenario()) == 7


async def _next(queue: asyncio.Queue) -> dict:
    """The next frame a viewer receives; fails instead of waiting for ever."""
    return json.loads(await asyncio.wait_for(queue.get(), 5))["data"]


def test_a_pause_between_two_batches_is_told_to_the_viewers() -> None:
    """The last frame of a run may say "running"; the viewers must still learn that it stopped."""

    async def scenario() -> tuple[dict, dict]:
        session = Session(_config())
        queue = session.subscribe()
        session.play()
        running = await _next(queue)
        # The frame has just gone out and the loop now sleeps until the next batch is due:
        # this pause lands between two batches, as most pauses do.
        session.pause()
        paused = await _next(queue)
        while paused["status"] != "paused":
            paused = await _next(queue)
        await session.stop()
        return running, paused

    running, paused = asyncio.run(scenario())
    assert running["status"] == "running"
    assert paused["status"] == "paused"
    assert paused["tick"] >= running["tick"]
    assert paused["rate"] == 0.0


def test_resettling_an_ended_world_is_told_to_the_viewers() -> None:
    from app.simulation.config import EventSpec

    async def scenario() -> dict:
        session = Session(_config())
        queue = session.subscribe()
        session.status = "stopped"  # as after an extinction
        await session.trigger(EventSpec(kind="migration", count=20))
        frame = await _next(queue)
        await session.stop()
        return frame

    assert asyncio.run(scenario())["status"] == "paused"


def test_an_event_asked_of_a_paused_world_is_told_to_the_viewers() -> None:
    """A paused world sends no frames by itself: the request must not vanish until the next tick."""
    from app.simulation.config import EventSpec

    async def scenario() -> dict:
        session = Session(_config())
        queue = session.subscribe()
        await session.trigger(EventSpec(kind="drought"))
        frame = await _next(queue)
        await session.stop()
        return frame

    frame = asyncio.run(scenario())
    assert frame["status"] == "paused"
    assert frame["tick"] == 0
    assert frame["waiting"] == ["drought"]
    assert frame["events"] == []
