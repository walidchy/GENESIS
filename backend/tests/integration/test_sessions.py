"""Live-session API: create, inspect, control, stream and remove."""

from __future__ import annotations

import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def _create(client: TestClient, **body) -> dict:
    response = client.post("/api/v1/sessions", json={"preset": "first-life", **body})
    assert response.status_code == 201, response.text
    return response.json()


def test_list_presets(client: TestClient) -> None:
    body = client.get("/api/v1/presets").json()
    assert len(body) == 10
    assert any(p["slug"] == "first-life" for p in body)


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
