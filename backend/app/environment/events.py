"""Environmental events: droughts, heatwaves, meteors and other disturbances.

An event is data (:class:`~app.simulation.config.EventSpec`), never code, and reaches the engine
in two ways: scheduled in the configuration, or triggered by hand during a run. Both go through
the same queue and are written to the event log with the tick they took effect. Replaying the
same log on the same seed therefore reproduces the same history, manual interventions included.

=============  ====================================================================
drought        food regrowth × (1 − strength) for ``duration`` ticks
bloom          food regrowth × (1 + 4 · strength) for ``duration`` ticks
heatwave       + 25° · strength everywhere for ``duration`` ticks
cold_snap      − 25° · strength everywhere for ``duration`` ticks
meteor         instant: injures bodies by distance, burns food, scorches the ground
migration      instant: ``count`` unrelated founders arrive around a point
=============  ====================================================================

Overlapping events combine: growth factors multiply and temperature shifts add.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from app.environment.climate import Climate
from app.environment.terrain import BIOME_KEYS, TEMP_OFFSET, Terrain
from app.simulation.config import EventSpec

FloatArray = NDArray[np.float64]

INSTANT = frozenset({"meteor", "migration"})
MAX_TEMPERATURE_SHIFT = 25.0
BLOOM_GAIN = 4.0
CRATER_SHARE = 0.55  # crater radius as a fraction of the blast radius
MAX_INJURY = 1.6  # health lost at the centre of a full-strength impact (1.0 is lethal)


@dataclass(frozen=True)
class ActiveEvent:
    """A lasting event and the first tick at which it no longer applies."""

    kind: str
    strength: float
    ends: int


def apply_events(climate: Climate, active: Iterable[ActiveEvent]) -> Climate:
    """Combine every active event with the base climate."""
    temperature, growth = climate.temperature, climate.growth
    for event in active:
        if event.kind == "drought":
            growth *= 1.0 - event.strength
        elif event.kind == "bloom":
            growth *= 1.0 + BLOOM_GAIN * event.strength
        elif event.kind == "heatwave":
            temperature += MAX_TEMPERATURE_SHIFT * event.strength
        elif event.kind == "cold_snap":
            temperature -= MAX_TEMPERATURE_SHIFT * event.strength
    return Climate(climate.light, climate.vision, temperature, growth, climate.season)


def impact_injury(distance: FloatArray, spec: EventSpec) -> FloatArray:
    """Health lost at a distance from an impact: linear falloff, zero at the blast radius."""
    return MAX_INJURY * spec.strength * np.clip(1.0 - distance / spec.radius, 0.0, 1.0)


def scorch(terrain: Terrain, x: float, y: float, radius: float) -> Terrain:
    """Terrain with the cells inside a crater turned volcanic (hot, hazardous, nearly barren)."""
    cx = (np.arange(terrain.nx) + 0.5) * terrain.cell
    cy = (np.arange(terrain.ny) + 0.5) * terrain.cell
    gx, gy = np.meshgrid(cx, cy)
    inside = terrain.geometry.distance(gx, gy, np.float64(x), np.float64(y)) <= radius
    volcanic = BIOME_KEYS.index("volcanic")
    biome = np.where(inside, volcanic, terrain.biome)
    temperature = terrain.temperature + TEMP_OFFSET[biome] - TEMP_OFFSET[terrain.biome]
    return terrain.with_fields(biome, temperature)
