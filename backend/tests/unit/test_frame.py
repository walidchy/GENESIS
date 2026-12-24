"""Frame serialization: shape, JSON-readiness and that it tracks the live state."""

from __future__ import annotations

import json

from app.simulation.engine import Engine
from app.simulation.presets import get_preset


def _engine() -> Engine:
    engine = Engine(get_preset("first-life").config)
    engine.run(40)
    return engine


def test_world_summary_describes_the_static_world() -> None:
    from app.simulation.frame import world_summary

    engine = _engine()
    summary = world_summary(engine)
    assert summary["width"] == engine.geometry.width
    assert len(summary["biome_palette"]) == len(summary["biome_names"])
    assert len(summary["biomes"]) == engine.terrain.ny
    assert len(summary["biomes"][0]) == engine.terrain.nx
    assert len(summary["obstacles"]) == engine.terrain.obstacle_r.size
    json.dumps(summary)  # must be JSON-serialisable


def test_frame_tracks_population_and_food() -> None:
    from app.simulation.frame import frame

    engine = _engine()
    payload = frame(engine)
    n = len(engine.population)
    assert payload["tick"] == engine.tick
    assert len(payload["organisms"]["x"]) == n
    assert len(payload["organisms"]["id"]) == n
    assert len(payload["food"]["x"]) == engine.food.count
    assert payload["metrics"]["population"] == n
    assert min(payload["organisms"]["energy"], default=0) >= 0.0
    json.dumps(payload)


def test_empty_population_frame_is_valid() -> None:
    from app.simulation.config import SimulationConfig
    from app.simulation.frame import frame

    engine = Engine(SimulationConfig(organisms={"initial_population": 0}))
    payload = frame(engine)
    assert payload["organisms"]["x"] == []
    json.dumps(payload)
