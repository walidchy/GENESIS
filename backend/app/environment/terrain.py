"""Procedural terrain: biomes, a temperature field, fertility, hazards and obstacles.

The terrain is a coarse grid of square cells (``terrain_cell_size`` world units a side). Every
cell is assigned a biome from two seeded fractal-noise fields — one standing for *moisture*,
one modulating *temperature* — read against a simplified Whittaker table of climate zones.
Fertility (how readily food grows), hazard (environmental damage) and a temperature offset
follow from the biome. Circular obstacles ("rocks") are placed by the ``world`` stream.

Determinism: every random draw comes from the ``world`` generator, so a seed and a world
configuration fully determine the terrain. The noise is plain value noise — a coarse lattice
of random values bilinearly interpolated and summed over octaves — which needs no third-party
noise library.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray

from app.simulation.config import WorldConfig
from app.simulation.geometry import Geometry

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

# Biome -> (fertility, hazard, temperature offset, display colour). Fertility weights food
# regeneration; hazard is scaled by MetabolismConfig.hazard_scale into health damage per tick;
# the offset shifts local temperature away from the latitude baseline.
BIOMES: dict[str, dict[str, object]] = {
    "grassland": {"fertility": 1.00, "hazard": 0.00, "temp_offset": 0.0, "colour": "#6f9e4c"},
    "forest": {"fertility": 1.35, "hazard": 0.00, "temp_offset": -1.5, "colour": "#3f7742"},
    "desert": {"fertility": 0.30, "hazard": 0.04, "temp_offset": 7.0, "colour": "#d8c27a"},
    "wetland": {"fertility": 1.55, "hazard": 0.02, "temp_offset": -0.5, "colour": "#4c8f7e"},
    "frozen": {"fertility": 0.35, "hazard": 0.05, "temp_offset": -12.0, "colour": "#cfe0e8"},
    "volcanic": {"fertility": 0.45, "hazard": 0.12, "temp_offset": 9.0, "colour": "#9a5347"},
}
BIOME_KEYS: tuple[str, ...] = tuple(BIOMES)


def _attr(name: str) -> FloatArray:
    return np.array([float(BIOMES[k][name]) for k in BIOME_KEYS], dtype=np.float64)  # type: ignore[arg-type]


FERTILITY = _attr("fertility")
HAZARD = _attr("hazard")
TEMP_OFFSET = _attr("temp_offset")


def value_noise(
    gen: np.random.Generator, ny: int, nx: int, period_cells: float, octaves: int = 4
) -> FloatArray:
    """A fractal value-noise field of shape ``(ny, nx)`` in ``[0, 1]``.

    Each octave lays a coarse lattice of uniform random values ``period_cells`` apart, samples
    it at every cell with bilinear interpolation, and adds it at half the previous amplitude.
    Complexity O(octaves · ny · nx).
    """
    field = np.zeros((ny, nx), dtype=np.float64)
    amplitude = 1.0
    total = 0.0
    period = max(2.0, float(period_cells))
    for _ in range(max(1, octaves)):
        gy = int(np.ceil(ny / period)) + 2
        gx = int(np.ceil(nx / period)) + 2
        lattice = gen.random((gy, gx))
        ys = np.arange(ny) / period
        xs = np.arange(nx) / period
        y0 = np.floor(ys).astype(np.int64)
        x0 = np.floor(xs).astype(np.int64)
        fy = (ys - y0)[:, None]
        fx = (xs - x0)[None, :]
        # Smoothstep easing removes the lattice's visible seams.
        fy = fy * fy * (3 - 2 * fy)
        fx = fx * fx * (3 - 2 * fx)
        v00 = lattice[np.ix_(y0, x0)]
        v01 = lattice[np.ix_(y0, x0 + 1)]
        v10 = lattice[np.ix_(y0 + 1, x0)]
        v11 = lattice[np.ix_(y0 + 1, x0 + 1)]
        top = v00 * (1 - fx) + v01 * fx
        bottom = v10 * (1 - fx) + v11 * fx
        field += amplitude * (top * (1 - fy) + bottom * fy)
        total += amplitude
        amplitude *= 0.5
        period /= 2.0
    return field / total


def _classify(moisture: FloatArray, temperature: FloatArray) -> IntArray:
    """Map (moisture in [0,1], temperature) to a biome index per cell (simplified Whittaker)."""
    biome = np.full(moisture.shape, BIOME_KEYS.index("grassland"), dtype=np.int64)
    cold = temperature < 2.0
    hot = temperature > 30.0
    dry = moisture < 0.35
    wet = moisture > 0.72
    biome[hot & dry] = BIOME_KEYS.index("desert")
    biome[hot & ~dry] = BIOME_KEYS.index("volcanic")
    biome[cold] = BIOME_KEYS.index("frozen")
    temperate = ~cold & ~hot
    biome[temperate & wet] = BIOME_KEYS.index("wetland")
    biome[temperate & (moisture > 0.5) & (moisture <= 0.72)] = BIOME_KEYS.index("forest")
    return biome


@dataclass(frozen=True)
class Terrain:
    """Static per-cell fields plus obstacles. Each cell covers a ``cell`` × ``cell`` square."""

    geometry: Geometry
    cell: float
    nx: int
    ny: int
    biome: IntArray  # (ny, nx) index into BIOME_KEYS
    temperature: FloatArray  # (ny, nx)
    obstacle_x: FloatArray
    obstacle_y: FloatArray
    obstacle_r: FloatArray
    relief: FloatArray  # (ny, nx) in [0, 1]: dry ground high, wet ground low. Display only.

    def with_fields(self, biome: IntArray, temperature: FloatArray) -> Terrain:
        """A copy with other biomes and temperatures (the terrain itself is immutable)."""
        return replace(self, biome=biome, temperature=temperature)

    def _cells(self, x: FloatArray, y: FloatArray) -> tuple[IntArray, IntArray]:
        cx = np.clip((np.asarray(x) / self.cell).astype(np.int64), 0, self.nx - 1)
        cy = np.clip((np.asarray(y) / self.cell).astype(np.int64), 0, self.ny - 1)
        return cx, cy

    def sample(
        self, x: FloatArray, y: FloatArray
    ) -> tuple[IntArray, FloatArray, FloatArray, FloatArray]:
        """At each point return ``(biome index, temperature, fertility, hazard)``."""
        cx, cy = self._cells(x, y)
        biome = self.biome[cy, cx]
        return biome, self.temperature[cy, cx], FERTILITY[biome], HAZARD[biome]

    def blocks(
        self, x: FloatArray, y: FloatArray, radius: FloatArray | float = 0.0
    ) -> NDArray[np.bool_]:
        """Whether a body of the given radius at each point overlaps any obstacle."""
        x = np.asarray(x, dtype=np.float64)
        if self.obstacle_r.size == 0:
            return np.zeros(x.shape, dtype=bool)
        dx, dy = self.geometry.delta(
            x[:, None], np.asarray(y)[:, None], self.obstacle_x[None, :], self.obstacle_y[None, :]
        )
        rad = np.broadcast_to(np.asarray(radius, dtype=np.float64), x.shape)[:, None]
        return (dx * dx + dy * dy <= (self.obstacle_r[None, :] + rad) ** 2).any(axis=1)


def build_terrain(world: WorldConfig, gen: np.random.Generator) -> Terrain:
    """Construct the terrain for a world configuration from the ``world`` random stream."""
    geometry = Geometry(world.width, world.height, world.boundary == "wrap")
    cell = world.terrain_cell_size
    nx = max(3, int(np.ceil(world.width / cell)))
    ny = max(3, int(np.ceil(world.height / cell)))
    period = max(2.0, world.terrain_scale / cell)

    if world.biome_layout == "uniform":
        biome = np.full((ny, nx), BIOME_KEYS.index(world.uniform_biome), dtype=np.int64)
        temperature = np.full((ny, nx), world.base_temperature, dtype=np.float64)
        temperature += TEMP_OFFSET[biome]
        relief = np.full((ny, nx), 0.5, dtype=np.float64)
    else:
        moisture = value_noise(gen, ny, nx, period)
        warmth = value_noise(gen, ny, nx, period * 1.3)
        latitude = np.linspace(0.5, -0.5, ny)[:, None] * np.ones((1, nx))
        if world.biome_layout == "bands":
            base = world.base_temperature + latitude * world.temperature_spread
        else:
            base = (
                world.base_temperature
                + (latitude + (warmth - 0.5) * 0.9) * world.temperature_spread
            )
        biome = _classify(moisture, base)
        temperature = base + TEMP_OFFSET[biome]
        relief = 1.0 - moisture

    if world.obstacle_count > 0:
        ox = gen.uniform(0, world.width, world.obstacle_count)
        oy = gen.uniform(0, world.height, world.obstacle_count)
        orad = gen.uniform(
            world.obstacle_radius_min, world.obstacle_radius_max, world.obstacle_count
        )
    else:
        ox = oy = orad = np.empty(0, dtype=np.float64)

    return Terrain(geometry, cell, nx, ny, biome, temperature, ox, oy, orad, relief)
