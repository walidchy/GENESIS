"""Serialize world state into compact, JSON-ready frames for streaming and rendering.

Two shapes:

* :func:`world_summary` — the *static* backdrop (dimensions, boundary, the biome grid with its
  colour palette, obstacles). Sent once when a viewer connects.
* :func:`frame` — one *dynamic* tick: organism state, food positions, light and season, active
  events, the events that wait for the next tick, and the latest metrics. Floats are rounded
  to keep payloads small. In a world with memory it also says how many places each organism
  remembers.

The frontend renders exactly these authoritative numbers; it never invents organism behaviour.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from app.environment.terrain import BIOME_KEYS, BIOMES
from app.organisms import memory

if TYPE_CHECKING:
    from app.simulation.engine import Engine

FOOD_COLOUR = "#9be08a"


def _round(values: np.ndarray, decimals: int = 1) -> list[float]:
    return np.round(np.asarray(values, dtype=np.float64), decimals).tolist()


def world_summary(engine: Engine) -> dict:
    """The static world: dimensions, biome grid, palette and obstacles."""
    terrain = engine.terrain
    palette = [BIOMES[key]["colour"] for key in BIOME_KEYS]
    return {
        "width": engine.geometry.width,
        "height": engine.geometry.height,
        "boundary": "wrap" if engine.geometry.wrap else "closed",
        "cell": terrain.cell,
        "biome_palette": palette,
        "biome_names": list(BIOME_KEYS),
        "biomes": terrain.biome.astype(int).tolist(),
        "obstacles": [
            {"x": round(float(x), 1), "y": round(float(y), 1), "r": round(float(r), 1)}
            for x, y, r in zip(
                terrain.obstacle_x, terrain.obstacle_y, terrain.obstacle_r, strict=True
            )
        ],
        "relief": np.round(terrain.relief, 3).tolist(),
        "version": engine.world_version,
        "food_colour": FOOD_COLOUR,
        # How memory is set up here, or None in a world where nobody remembers anything.
        "memory": (
            {
                "slots": engine.config.organisms.memory.slots,
                "radius": engine.config.organisms.memory.radius,
                "share": engine.config.organisms.memory.share,
            }
            if engine.remembers
            else None
        ),
    }


def frame(engine: Engine) -> dict:
    """One tick of dynamic state: organisms, food and the latest metrics."""
    pop = engine.population
    capacity = pop.capacity(engine.config.organisms.metabolism.energy_capacity)
    energy_fraction = np.clip(pop.energy / np.maximum(capacity, 1e-9), 0.0, 1.0)
    organisms = {
        "id": pop.id.astype(int).tolist(),
        "x": _round(pop.x),
        "y": _round(pop.y),
        "heading": _round(pop.heading, 2),
        "size": _round(pop.size, 2),
        "energy": _round(energy_fraction, 2),
        "generation": pop.generation.astype(int).tolist(),
        "speed": _round(pop.speed, 2),
        "health": _round(pop.health, 2),
        "species": pop.species.astype(int).tolist(),
        "diet": _round(pop.phenotype["carnivory"], 2),
        "swift": _round(pop.phenotype["max_speed"], 2),
    }
    if engine.remembers:
        # Places each organism remembers now; -1 for one whose line was founded without memory.
        has = memory.marked(pop.lineage, engine.config.organisms.memory.share)
        count = memory.held(pop.acquired["memory"])
        organisms["memory"] = np.where(has, count, -1).astype(int).tolist()
    return {
        "tick": engine.tick,
        "organisms": organisms,
        "food": {"x": _round(engine.food.x), "y": _round(engine.food.y)},
        "climate": {
            "light": round(engine.climate.light, 3),
            "temperature": round(engine.climate.temperature, 1),
            "growth": round(engine.climate.growth, 2),
            "season": engine.climate.season,
        },
        "events": [
            {"kind": event.kind, "strength": event.strength, "ends": event.ends}
            for event in engine.active_events
        ],
        # Asked for and not begun yet: an event takes effect at the start of the next tick.
        "waiting": [spec.kind for spec, _ in engine.queued_events],
        "world_version": engine.world_version,
        "metrics": engine.latest,
    }
