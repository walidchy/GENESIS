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


def test_a_world_without_memory_says_nothing_about_it() -> None:
    from app.simulation.frame import frame, world_summary

    engine = _engine()
    assert world_summary(engine)["memory"] is None
    assert "memory" not in frame(engine)["organisms"]


def test_a_world_with_memory_says_how_many_places_each_organism_holds() -> None:
    import numpy as np

    from app.organisms import memory
    from app.simulation.frame import frame, world_summary

    engine = Engine(get_preset("remembered-places").config)
    engine.run(300)
    pop = engine.population
    assert world_summary(engine)["memory"] == {"slots": 4, "radius": 30.0, "share": 0.5}

    held = np.array(frame(engine)["organisms"]["memory"])
    has = memory.marked(pop.lineage, 0.5)
    assert held.shape == (len(pop),)
    assert has.any()  # both lines are still alive in this run
    assert (~has).any()
    # An organism of the line founded without memory is told apart from one that could
    # remember and holds nothing yet.
    assert (held[~has] == -1).all()
    assert (held[has] >= 0).all()
    assert held.max() <= 4
    stored = pop.acquired["memory"][:, :, memory.KIND] != memory.EMPTY
    assert (held[has] == stored[has].sum(axis=1)).all()
    assert held[has].sum() > 0  # somebody has eaten by now
    json.dumps(frame(engine))


def test_an_event_waits_in_the_frame_until_the_tick_that_starts_it() -> None:
    from app.simulation.config import EventSpec
    from app.simulation.frame import frame

    engine = _engine()
    assert frame(engine)["waiting"] == []
    engine.trigger(EventSpec(kind="drought", duration=50))
    engine.trigger(EventSpec(kind="meteor"))
    asked = frame(engine)
    assert asked["waiting"] == ["drought", "meteor"]
    assert asked["events"] == []  # nothing has happened yet

    engine.step()
    begun = frame(engine)
    assert begun["waiting"] == []
    # The drought lasts; the meteor struck at once and is in the log, not among the lasting.
    assert [event["kind"] for event in begun["events"]] == ["drought"]
    assert [event["kind"] for event in engine.event_log] == ["drought", "meteor"]
