"""Live-session API: create, inspect, control, stream and remove."""

from __future__ import annotations

import time

import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

from app.realtime.sessions import ABANDONED_AFTER

pytestmark = pytest.mark.integration


def _create(client: TestClient, **body) -> dict:
    response = client.post("/api/v1/sessions", json={"preset": "first-life", **body})
    assert response.status_code == 201, response.text
    return response.json()


def test_list_presets(client: TestClient) -> None:
    body = client.get("/api/v1/presets").json()
    assert len(body) == 18
    assert any(p["slug"] == "first-life" for p in body)


def test_a_session_can_be_opened_only_to_be_watched(client: TestClient) -> None:
    manager = client.app.state.sessions
    watched_only = _create(client, ephemeral=True)
    ordinary = _create(client)
    assert manager.get(watched_only["id"]).ephemeral is True
    assert manager.get(ordinary["id"]).ephemeral is False


def test_a_watched_only_session_can_be_kept_by_the_page_that_carries_on_with_it(
    client: TestClient,
) -> None:
    manager = client.app.state.sessions
    world = _create(client, ephemeral=True)
    client.post(f"/api/v1/sessions/{world['id']}/control", json={"action": "step"})

    kept = client.post(f"/api/v1/sessions/{world['id']}/keep")
    assert kept.status_code == 200, kept.text
    # The same world at the same moment, not a new one.
    assert kept.json()["id"] == world["id"]
    assert kept.json()["tick"] == 1
    assert manager.get(world["id"]).ephemeral is False

    # Unwatched for however long, it is no longer dropped.
    manager.sweep(time.monotonic() + 1000 * ABANDONED_AFTER)
    assert manager.get(world["id"]) is not None


def test_a_session_that_is_gone_cannot_be_kept(client: TestClient) -> None:
    assert client.post("/api/v1/sessions/nothere/keep").status_code == 404


def test_create_and_fetch_session(client: TestClient) -> None:
    created = _create(client)
    sid = created["id"]
    assert created["status"] == "paused"
    assert created["tick"] == 0

    listed = client.get("/api/v1/sessions").json()
    assert any(s["id"] == sid for s in listed)

    detail = client.get(f"/api/v1/sessions/{sid}").json()
    assert detail["id"] == sid
    assert "metrics" in detail

    world = client.get(f"/api/v1/sessions/{sid}/world").json()
    assert len(world["biomes"]) > 0
    assert "biome_palette" in world

    frame = client.get(f"/api/v1/sessions/{sid}/frame").json()
    assert len(frame["organisms"]["x"]) == detail["population"]


def test_step_advances_one_tick(client: TestClient) -> None:
    sid = _create(client)["id"]
    body = client.post(f"/api/v1/sessions/{sid}/control", json={"action": "step"}).json()
    assert body["tick"] == 1


def test_speed_and_pause_controls(client: TestClient) -> None:
    sid = _create(client)["id"]
    body = client.post(f"/api/v1/sessions/{sid}/control", json={"action": "speed", "speed": 120})
    assert body.json()["speed"] == 120
    paused = client.post(f"/api/v1/sessions/{sid}/control", json={"action": "pause"})
    assert paused.json()["status"] == "paused"


def test_reset_returns_to_tick_zero(client: TestClient) -> None:
    sid = _create(client)["id"]
    client.post(f"/api/v1/sessions/{sid}/control", json={"action": "step"})
    reset = client.post(f"/api/v1/sessions/{sid}/control", json={"action": "reset"}).json()
    assert reset["tick"] == 0


def test_delete_then_missing(client: TestClient) -> None:
    sid = _create(client)["id"]
    assert client.delete(f"/api/v1/sessions/{sid}").status_code == 204
    assert client.get(f"/api/v1/sessions/{sid}").status_code == 404


def test_unknown_preset_and_bad_config(client: TestClient) -> None:
    assert client.post("/api/v1/sessions", json={"preset": "nope"}).status_code == 404
    bad = client.post("/api/v1/sessions", json={"config": {"world": {"width": 5}}})
    assert bad.status_code == 422  # width below its minimum


def test_websocket_streams_world_then_frames(client: TestClient) -> None:
    sid = _create(client)["id"]
    with client.websocket_connect(f"/api/v1/sessions/{sid}/stream") as ws:
        world = ws.receive_json()
        assert world["type"] == "world"
        first = ws.receive_json()
        assert first["type"] == "frame"
        assert first["data"]["tick"] == 0
        ws.send_json({"action": "step"})
        # The step broadcasts a new frame.
        updated = ws.receive_json()
        assert updated["type"] == "frame"
        assert updated["data"]["tick"] >= 1


def test_websocket_rejects_unknown_session(client: TestClient) -> None:
    # The server closes with code 4404 for a session that does not exist, which the test client
    # surfaces as a WebSocketDisconnect.
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/api/v1/sessions/missing/stream") as ws,
    ):
        ws.receive_json()


def _steps(client: TestClient, sid: str, count: int) -> None:
    for _ in range(count):
        client.post(f"/api/v1/sessions/{sid}/control", json={"action": "step"})


def test_events_are_applied_and_listed(client: TestClient) -> None:
    sid = _create(client)["id"]
    event = {"kind": "meteor", "x": 300, "y": 300, "radius": 150}
    assert client.post(f"/api/v1/sessions/{sid}/events", json=event).status_code == 200
    _steps(client, sid, 1)
    timeline = client.get(f"/api/v1/sessions/{sid}/timeline").json()
    assert [(e["kind"], e["source"]) for e in timeline["events"]] == [("meteor", "manual")]
    assert client.get(f"/api/v1/sessions/{sid}/world").json()["version"] == 1
    bad = client.post(f"/api/v1/sessions/{sid}/events", json={"kind": "sharknado"})
    assert bad.status_code == 422


def test_branching_leaves_the_original_alone(client: TestClient) -> None:
    sid = _create(client)["id"]
    _steps(client, sid, 6)
    frame = client.get(f"/api/v1/sessions/{sid}/frame").json()
    event = {"kind": "meteor", "x": 500, "y": 500, "radius": 400, "strength": 1}
    response = client.post(f"/api/v1/sessions/{sid}/branch", json={"tick": 4, "event": event})
    assert response.status_code == 201
    branch = response.json()
    assert (branch["tick"], branch["parent"], branch["branch_tick"]) == (4, sid, 4)
    _steps(client, branch["id"], 2)
    other = client.get(f"/api/v1/sessions/{branch['id']}/frame").json()
    assert other["tick"] == frame["tick"] == 6
    assert len(other["organisms"]["id"]) < len(frame["organisms"]["id"])
    assert client.get(f"/api/v1/sessions/{sid}/frame").json()["organisms"] == frame["organisms"]
    late = client.post(f"/api/v1/sessions/{sid}/branch", json={"tick": 999})
    assert late.status_code == 400


def test_inspecting_an_organism(client: TestClient) -> None:
    created = client.post("/api/v1/sessions", json={"preset": "neural-minds"}).json()
    _steps(client, created["id"], 2)
    body = client.get(f"/api/v1/sessions/{created['id']}/organisms/0").json()
    assert body["alive"]
    assert len(body["network"]["activations"]) == 3
    missing = client.get(f"/api/v1/sessions/{created['id']}/organisms/99999")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_species_tree(client: TestClient) -> None:
    sid = _create(client)["id"]
    body = client.get(f"/api/v1/sessions/{sid}/species").json()
    assert body["living"] >= 1
    root = body["species"][0]
    assert root["parent"] is None
    assert root["population"] == root["peak"] > 0
    assert "size" in root["traits"]


def test_snapshot_download_and_restore(client: TestClient) -> None:
    sid = _create(client)["id"]
    _steps(client, sid, 3)
    download = client.get(f"/api/v1/sessions/{sid}/snapshot")
    assert "attachment" in download.headers["content-disposition"]
    restored = client.post("/api/v1/sessions/restore", content=download.content)
    assert restored.status_code == 201
    assert restored.json()["tick"] == 3
    assert (
        restored.json()["population"] == client.get(f"/api/v1/sessions/{sid}").json()["population"]
    )
    refused = client.post("/api/v1/sessions/restore", content=b"not a snapshot")
    assert refused.status_code == 400


def test_oversized_uploads_and_populations_are_refused(client: TestClient) -> None:
    client.app.state.settings.max_upload_bytes = 2048
    big = client.post("/api/v1/sessions/restore", content=b"x" * 5000)
    assert big.status_code == 413
    config = {"organisms": {"max_population": 20000}}
    assert client.post("/api/v1/sessions", json={"config": config}).status_code == 422


def test_running_session_streams_and_stays_responsive(client: TestClient) -> None:
    sid = _create(client)["id"]
    with client.websocket_connect(f"/api/v1/sessions/{sid}/stream") as ws:
        ws.receive_json()
        ws.receive_json()
        ws.send_json({"action": "speed", "speed": 60})
        ws.send_text("{ not json")  # ignored, must not end the stream
        ws.send_text("next")  # asked by a viewer that never said it sets its own pace: ignored
        ws.send_json({"action": "play"})
        ticks = [ws.receive_json()["data"]["tick"] for _ in range(4)]
        assert ticks == sorted(ticks)
        assert ticks[-1] > ticks[0]
        assert client.get(f"/api/v1/sessions/{sid}").json()["status"] == "running"
    client.post(f"/api/v1/sessions/{sid}/control", json={"action": "pause"})


def test_a_viewer_that_sets_its_own_pace_is_sent_a_frame_only_when_it_asks(
    client: TestClient,
) -> None:
    """A browser reads its socket whether or not its page keeps up. A page that asks for each
    frame is sent the latest when it asks, and none of those it had no time for."""
    sid = _create(client)["id"]
    with client.websocket_connect(f"/api/v1/sessions/{sid}/stream?paced=true") as ws:
        assert ws.receive_json()["type"] == "world"
        assert ws.receive_json()["data"]["tick"] == 0
        # It does not answer the first frame yet, as a page busy drawing would not.
        _steps(client, sid, 5)
        ws.send_text("next")
        assert ws.receive_json()["data"]["tick"] == 5
        # Asked before there is anything new: the next frame goes out as soon as it is made.
        ws.send_text("next")
        _steps(client, sid, 1)
        assert ws.receive_json()["data"]["tick"] == 6


def test_a_meteor_sends_the_new_terrain_to_viewers(client: TestClient) -> None:
    sid = _create(client)["id"]
    with client.websocket_connect(f"/api/v1/sessions/{sid}/stream") as ws:
        ws.receive_json()
        ws.receive_json()
        client.post(f"/api/v1/sessions/{sid}/events", json={"kind": "meteor"})
        # The world is paused: it says at once that a meteor waits, and nothing has changed yet.
        asked = ws.receive_json()
        assert asked["data"]["waiting"] == ["meteor"]
        assert "world" not in asked
        assert asked["data"]["new_events"] == []
        ws.send_json({"action": "step"})
        hit = ws.receive_json()
        assert hit["world"]["version"] == 1
        assert hit["data"]["waiting"] == []
        assert [e["kind"] for e in hit["data"]["new_events"]] == ["meteor"]
        ws.send_json({"action": "step"})
        after = ws.receive_json()
        assert "world" not in after
        assert after["data"]["new_events"] == []


def test_websocket_refuses_foreign_pages(client: TestClient) -> None:
    sid = _create(client)["id"]
    url = f"/api/v1/sessions/{sid}/stream"
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(url, headers={"origin": "https://evil.example"}) as ws,
    ):
        ws.receive_json()
    with client.websocket_connect(url, headers={"origin": "http://127.0.0.1:5173"}) as ws:
        assert ws.receive_json()["type"] == "world"
