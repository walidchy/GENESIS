"""Live sessions: who is dropped and when, the engine's lock, and what a viewer is sent.

The lifecycle rules keep abandoned viewer sessions from pinning the CPU or accumulating
without bound: a running session pauses when its last viewer leaves, a session opened only to
be watched is dropped once nobody watches it, and creating over the limit reclaims unwatched
sessions, the longest unwatched first. A viewer that reads slowly is sent the latest frame,
together with what the frames it skipped said only once.
"""

from __future__ import annotations

import asyncio
import json
import threading
import time

import pytest

from app.realtime.sessions import (
    ABANDONED_AFTER,
    MAX_EVENTS_OWED,
    Broadcast,
    Session,
    SessionManager,
    Viewer,
)
from app.simulation.config import EventSpec
from app.simulation.presets import get_preset


def _config():
    return get_preset("first-life").config


def test_unsubscribe_pauses_session_with_no_viewers() -> None:
    session = Session(_config())
    session.status = "running"
    viewer = session.subscribe()
    session.unsubscribe(viewer)
    assert session.status == "paused"
    assert not session.watched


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


def test_reclaim_drops_the_longest_unwatched_and_not_simply_the_oldest() -> None:
    manager = SessionManager(limit=2)
    # The older session is a timeline somebody looked at a moment ago; the newer one was
    # opened long ago by a tab that is gone, and never watched since.
    looked_at = manager.create(_config())
    abandoned = manager.create(_config())
    abandoned._left = time.monotonic() - 3600
    looked_at.unsubscribe(looked_at.subscribe())
    manager.create(_config())
    assert manager.get(abandoned.id) is None
    assert manager.get(looked_at.id) is not None


def test_a_world_opened_only_to_be_watched_is_dropped_once_nobody_watches_it() -> None:
    manager = SessionManager(limit=8)
    world = manager.add(Session(_config(), ephemeral=True))
    now = time.monotonic()

    # Just created, its page has not opened its stream yet: it is given the time to.
    manager.sweep(now + ABANDONED_AFTER / 2)
    assert manager.get(world.id) is world

    # Watched, however long: kept.
    viewer = world.subscribe()
    manager.sweep(now + 100 * ABANDONED_AFTER)
    assert manager.get(world.id) is world

    # Its viewer leaves. Soon after it is still there, for a connection that comes back.
    world.unsubscribe(viewer)
    left = time.monotonic()
    manager.sweep(left + ABANDONED_AFTER / 2)
    assert manager.get(world.id) is world

    manager.sweep(left + ABANDONED_AFTER + 1)
    assert manager.get(world.id) is None
    assert world.status == "stopped"


def test_an_ordinary_world_is_not_dropped_for_being_unwatched() -> None:
    manager = SessionManager(limit=8)
    timeline = manager.create(_config())  # a lab keeps timelines that are not on screen
    manager.sweep(time.monotonic() + 1000 * ABANDONED_AFTER)
    assert manager.get(timeline.id) is timeline


def test_adding_a_world_sweeps_the_abandoned_ones_first() -> None:
    manager = SessionManager(limit=8)
    abandoned = manager.add(Session(_config(), ephemeral=True))
    abandoned._left = time.monotonic() - ABANDONED_AFTER - 1
    kept = manager.create(_config())
    manager.create(_config())
    assert manager.get(abandoned.id) is None
    assert manager.get(kept.id) is kept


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


async def _message(viewer: Viewer) -> dict:
    """The next message a viewer is sent; fails instead of waiting for ever."""
    return json.loads(await asyncio.wait_for(viewer.next(), 5))


async def _next(viewer: Viewer) -> dict:
    """The frame of the next message a viewer is sent."""
    return (await _message(viewer))["data"]


def test_a_pause_between_two_batches_is_told_to_the_viewers() -> None:
    """The last frame of a run may say "running"; the viewers must still learn that it stopped."""

    async def scenario() -> tuple[dict, dict]:
        session = Session(_config())
        viewer = session.subscribe()
        session.play()
        running = await _next(viewer)
        # The frame has just gone out and the loop now sleeps until the next batch is due:
        # this pause lands between two batches, as most pauses do.
        session.pause()
        paused = await _next(viewer)
        while paused["status"] != "paused":
            paused = await _next(viewer)
        await session.stop()
        return running, paused

    running, paused = asyncio.run(scenario())
    assert running["status"] == "running"
    assert paused["status"] == "paused"
    assert paused["tick"] >= running["tick"]
    assert paused["rate"] == 0.0


def test_a_play_that_arrives_while_the_pause_is_being_told_still_runs_the_world() -> None:
    """The loop tells its viewers of a pause before it ends. A play that lands during the telling
    finds the loop still alive and starts no other, so the loop itself must go round again:
    otherwise the world says "running" and stands still."""

    async def scenario() -> tuple[dict, dict]:
        session = Session(_config())
        viewer = session.subscribe()
        encode = session._encode
        telling, go_on = threading.Event(), threading.Event()

        def held_while_paused() -> Broadcast:
            if session.status == "paused":
                telling.set()
                go_on.wait(10)
            return encode()

        session._encode = held_while_paused
        session.play()
        await _next(viewer)
        session.pause()
        await asyncio.to_thread(telling.wait, 10)  # the loop is now making the "paused" frame
        session.play()
        stood = {"tick": session.engine.tick}
        go_on.set()
        frame = await _next(viewer)
        while frame["tick"] <= stood["tick"]:
            frame = await _next(viewer)
        await session.stop()
        return stood, frame

    stood, later = asyncio.run(scenario())
    assert later["tick"] > stood["tick"]
    assert later["status"] == "running"


def test_resettling_an_ended_world_is_told_to_the_viewers() -> None:
    async def scenario() -> dict:
        session = Session(_config())
        viewer = session.subscribe()
        session.status = "stopped"  # as after an extinction
        await session.trigger(EventSpec(kind="migration", count=20))
        frame = await _next(viewer)
        await session.stop()
        return frame

    assert asyncio.run(scenario())["status"] == "paused"


def test_an_event_asked_of_a_paused_world_is_told_to_the_viewers() -> None:
    """A paused world sends no frames by itself: the request must not vanish until the next tick."""

    async def scenario() -> dict:
        session = Session(_config())
        viewer = session.subscribe()
        await session.trigger(EventSpec(kind="drought"))
        frame = await _next(viewer)
        await session.stop()
        return frame

    frame = asyncio.run(scenario())
    assert frame["status"] == "paused"
    assert frame["tick"] == 0
    assert frame["waiting"] == ["drought"]
    assert frame["events"] == []


def test_a_viewer_that_reads_slowly_is_sent_the_latest_frame() -> None:
    async def scenario() -> tuple[dict, bool]:
        viewer = Viewer()
        for tick in (1, 2, 3):
            viewer.offer(Broadcast(f'"tick":{tick}'))
        latest = await _message(viewer)
        try:
            await asyncio.wait_for(viewer.next(), 0.05)
        except TimeoutError:
            return latest, True
        return latest, False

    latest, waited = asyncio.run(scenario())
    assert latest == {"type": "frame", "data": {"tick": 3, "new_events": []}}
    assert waited  # the frames in between are gone: there is nothing more to send


def test_what_a_skipped_frame_said_only_once_is_still_sent() -> None:
    """A frame carries the world when the terrain changed and the events that began, once.
    A viewer that skips that frame must find both in the next one it reads."""

    async def scenario() -> tuple[list[dict], dict, dict]:
        session = Session(_config())
        attentive, slow = session.subscribe(), session.subscribe()
        await session.trigger(EventSpec(kind="meteor"))
        read = [await _message(attentive)]  # the meteor waits for the next tick
        await session.step_once()
        read.append(await _message(attentive))  # it struck: the terrain changed
        await session.step_once()
        read.append(await _message(attentive))
        skipped_to = await _message(slow)
        await session.step_once()
        after = await _message(slow)
        await session.stop()
        return read, skipped_to, after

    read, skipped_to, after = asyncio.run(scenario())
    asked, struck, later = read
    assert "world" not in asked
    assert asked["data"]["new_events"] == []
    assert struck["world"]["version"] == 1
    assert [event["kind"] for event in struck["data"]["new_events"]] == ["meteor"]
    assert "world" not in later
    assert later["data"]["new_events"] == []

    assert skipped_to["data"]["tick"] == 2  # the latest frame, not the first it missed
    assert skipped_to["world"] == struck["world"]
    assert skipped_to["data"]["new_events"] == struck["data"]["new_events"]
    assert "world" not in after
    assert after["data"]["new_events"] == []


def test_a_viewer_that_does_not_read_is_owed_only_so_many_events() -> None:
    async def scenario() -> dict:
        viewer = Viewer()
        for number in range(MAX_EVENTS_OWED + 5):
            viewer.offer(Broadcast('"tick":0', events=[f'{{"number":{number}}}']))
        return await _message(viewer)

    events = asyncio.run(scenario())["data"]["new_events"]
    assert [event["number"] for event in events] == list(range(5, MAX_EVENTS_OWED + 5))


def test_a_reset_forgets_what_a_viewer_had_not_read() -> None:
    """The events of the world that is gone must not be drawn on the one that replaces it."""

    async def scenario() -> dict:
        session = Session(_config())
        viewer = session.subscribe()
        await session.trigger(EventSpec(kind="meteor"))
        await session.step_once()
        await session.reset()
        message = await _message(viewer)
        await session.stop()
        return message

    message = asyncio.run(scenario())
    assert message["data"]["tick"] == 0
    assert message["data"]["new_events"] == []
    assert message["world"]["version"] == 0


def test_a_viewer_waiting_through_a_reset_is_sent_the_frame_after_it() -> None:
    """A frame offered and then forgotten wakes the reader for nothing: it must go on waiting
    and never send a message with no frame in it."""

    async def scenario() -> dict:
        viewer = Viewer()
        reading = asyncio.ensure_future(viewer.next())
        await asyncio.sleep(0)  # the reader now waits
        viewer.offer(Broadcast('"tick":7'))
        viewer.forget()
        await asyncio.sleep(0.05)
        assert not reading.done()
        viewer.offer(Broadcast('"tick":0'))
        return json.loads(await asyncio.wait_for(reading, 5))

    assert asyncio.run(scenario())["data"] == {"tick": 0, "new_events": []}
