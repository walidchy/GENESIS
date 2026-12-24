"""SessionManager reclaim and viewer-driven auto-pause.

These guard the lifecycle rules that keep abandoned viewer sessions from pinning the CPU or
accumulating without bound: a running session pauses when its last viewer leaves, and creating
over the limit reclaims idle (unsubscribed) sessions oldest-first.
"""

from __future__ import annotations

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
