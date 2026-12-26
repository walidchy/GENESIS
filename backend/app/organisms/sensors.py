"""What an organism perceives: a fixed vector of normalized senses.

Each tick every organism reads the same senses, all scaled into ``[-1, 1]`` so a controller
(rule-based or neural) sees comparable magnitudes:

===  ==========================  ===================================================
 0   food_sin                    left/right bearing to the nearest food in range
 1   food_cos                    front/back bearing to the nearest food in range
 2   food_proximity              ``1 − distance/sensor_range`` (0 when no food is sensed)
 3   neighbour_sin               bearing to the nearest *other* organism
 4   neighbour_cos
 5   energy                      current energy as a fraction of capacity (centred)
 6   health                      current health (centred)
 7   thermal                     signed comfort: <0 too cold, >0 too hot
 8   prey_sin                    bearing to the nearest grazer (read by hunters only)
 9   prey_cos
10   prey_proximity
11   threat_sin                  bearing to the nearest hunter (read by grazers only)
12   threat_cos
13   threat_proximity
===  ==========================  ===================================================

Bearings are relative to the organism's heading, so "ahead" is the same sense for everyone.
Nearest-neighbour queries go through the spatial index, so sensing never compares all pairs.

In a world whose organisms remember places, six more senses follow these fourteen. They read
the organism's own memory, not the world; see :func:`app.organisms.memory.senses`.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.organisms.memory import MEMORY_SENSES
from app.organisms.physiology import DAMAGE_GRACE
from app.simulation.geometry import wrap_angle
from app.simulation.spatial import NeighbourIndex

FloatArray = NDArray[np.float64]

SENSOR_NAMES: tuple[str, ...] = (
    "food_sin",
    "food_cos",
    "food_proximity",
    "neighbour_sin",
    "neighbour_cos",
    "energy",
    "health",
    "thermal",
    "prey_sin",
    "prey_cos",
    "prey_proximity",
    "threat_sin",
    "threat_cos",
    "threat_proximity",
)
SENSOR_COUNT = len(SENSOR_NAMES)


def sensor_names(remembers: bool) -> tuple[str, ...]:
    """The senses of a world, in order: the fixed ones, then those of memory if it has any."""
    return SENSOR_NAMES + MEMORY_SENSES if remembers else SENSOR_NAMES


def _bearing(heading: FloatArray, dx: FloatArray, dy: FloatArray) -> tuple[FloatArray, FloatArray]:
    relative = wrap_angle(np.arctan2(dy, dx) - heading)
    return np.sin(relative), np.cos(relative)


def _toward_nearest(
    index: NeighbourIndex,
    x: FloatArray,
    y: FloatArray,
    radius: FloatArray,
    heading: FloatArray,
    exclude: NDArray[np.int64] | None = None,
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Return ``(sin, cos, proximity)`` to the nearest point per query, zeros where none."""
    near = index.nearest(x, y, radius, exclude)
    found = near.found
    sin, cos = _bearing(heading, near.dx, near.dy)
    proximity = 1.0 - np.where(found, near.dist, 0.0) / np.maximum(radius, 1e-9)
    return (
        np.where(found, sin, 0.0),
        np.where(found, cos, 0.0),
        np.where(found, np.clip(proximity, 0.0, 1.0), 0.0),
    )


def sense(
    pop,
    food: NeighbourIndex,
    organisms: NeighbourIndex,
    temperature: FloatArray,
    capacity: FloatArray,
    hunters: NDArray[np.bool_] | None = None,
    vision: float = 1.0,
) -> FloatArray:
    """Build the ``(N, SENSOR_COUNT)`` sensor matrix for the whole population.

    ``hunters`` marks the organisms that hunt; without any, the prey and threat senses stay 0.
    ``vision`` scales every sensing range (darkness shortens sight).
    """
    n = len(pop)
    out = np.zeros((n, SENSOR_COUNT), dtype=np.float64)
    if n == 0:
        return out
    sensor_range = pop.phenotype["sensor_range"] * vision

    f_sin, f_cos, f_prox = _toward_nearest(food, pop.x, pop.y, sensor_range, pop.heading)
    self_idx = np.arange(n, dtype=np.int64)
    n_sin, n_cos, _ = _toward_nearest(organisms, pop.x, pop.y, sensor_range, pop.heading, self_idx)

    out[:, 0] = f_sin
    out[:, 1] = f_cos
    out[:, 2] = f_prox
    out[:, 3] = n_sin
    out[:, 4] = n_cos
    out[:, 5] = np.clip(pop.energy / np.maximum(capacity, 1e-9), 0.0, 1.0) * 2.0 - 1.0
    out[:, 6] = pop.health * 2.0 - 1.0
    optimum = pop.phenotype["thermal_optimum"]
    tolerance = pop.phenotype["thermal_tolerance"]
    out[:, 7] = np.clip((temperature - optimum) / (tolerance + DAMAGE_GRACE), -1.0, 1.0)
    if hunters is not None and hunters.any() and not hunters.all():
        for column, seekers, targets in ((8, hunters, ~hunters), (11, ~hunters, hunters)):
            index = NeighbourIndex(organisms.geometry, pop.x[targets], pop.y[targets])
            senses = _toward_nearest(
                index, pop.x[seekers], pop.y[seekers], sensor_range[seekers], pop.heading[seekers]
            )
            out[seekers, column : column + 3] = np.column_stack(senses)
    return out
