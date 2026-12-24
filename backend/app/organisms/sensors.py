"""What an organism perceives: a fixed vector of normalized senses.

Each tick every organism reads the same eight senses, all scaled into ``[-1, 1]`` so a
controller (rule-based or neural) sees comparable magnitudes:

===  ==========================  ===================================================
 0   food_sin                    left/right bearing to the nearest food in range
 1   food_cos                    front/back bearing to the nearest food in range
 2   food_proximity              ``1 − distance/sensor_range`` (0 when no food is sensed)
 3   neighbour_sin               bearing to the nearest *other* organism
 4   neighbour_cos
 5   energy                      current energy as a fraction of capacity (centred)
 6   health                      current health (centred)
 7   thermal                     signed comfort: <0 too cold, >0 too hot
===  ==========================  ===================================================

Bearings are relative to the organism's heading, so "ahead" is the same sense for everyone.
Nearest-neighbour queries use the spatial grid the engine already builds, so sensing adds no
extra all-pairs work.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.organisms.physiology import DAMAGE_GRACE
from app.simulation.geometry import Geometry, wrap_angle
from app.simulation.spatial import SpatialHashGrid, first_per_query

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
)
SENSOR_COUNT = len(SENSOR_NAMES)


def _bearing(
    heading: FloatArray, dx: FloatArray, dy: FloatArray
) -> tuple[FloatArray, FloatArray]:
    relative = wrap_angle(np.arctan2(dy, dx) - heading)
    return np.sin(relative), np.cos(relative)


def _nearest(
    grid: SpatialHashGrid,
    x: FloatArray,
    y: FloatArray,
    radius: FloatArray,
    heading: FloatArray,
    exclude: NDArray[np.int64] | None,
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Return ``(sin, cos, proximity)`` to the nearest point per query, zeros where none."""
    n = x.shape[0]
    sin = np.zeros(n)
    cos = np.zeros(n)
    proximity = np.zeros(n)
    pairs = grid.query(x, y, radius, exclude=exclude)
    if len(pairs) == 0:
        return sin, cos, proximity
    pick = first_per_query(pairs.query, pairs.dist, n)
    found = pick >= 0
    idx = pick[found]
    s, c = _bearing(heading[found], pairs.dx[idx], pairs.dy[idx])
    sin[found] = s
    cos[found] = c
    proximity[found] = 1.0 - pairs.dist[idx] / np.maximum(radius[found], 1e-9)
    return sin, cos, np.clip(proximity, 0.0, 1.0)


def sense(
    pop,
    food_grid: SpatialHashGrid,
    organism_grid: SpatialHashGrid,
    geometry: Geometry,
    temperature: FloatArray,
    capacity: FloatArray,
) -> FloatArray:
    """Build the ``(N, SENSOR_COUNT)`` sensor matrix for the whole population."""
    n = len(pop)
    out = np.zeros((n, SENSOR_COUNT), dtype=np.float64)
    if n == 0:
        return out
    sensor_range = pop.phenotype["sensor_range"]

    f_sin, f_cos, f_prox = _nearest(food_grid, pop.x, pop.y, sensor_range, pop.heading, None)
    self_idx = np.arange(n, dtype=np.int64)
    n_sin, n_cos, _ = _nearest(
        organism_grid, pop.x, pop.y, sensor_range, pop.heading, self_idx
    )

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
    return out
