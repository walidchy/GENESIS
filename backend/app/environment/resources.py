"""The food field: plant pellets that regenerate where the land is fertile.

Food is a flat list of pellet positions. Each tick the field spawns an expected
``λ = regen_rate · (1 − F/K)`` new pellets (Poisson), so growth is fast when food is scarce
and stops at the carrying capacity ``K = max_food`` — a logistic ceiling, not a hard clamp.
Spawn locations are drawn with probability proportional to each terrain cell's fertility, so
forests and wetlands fill in faster than deserts. ``patchiness`` is the power the fertility is
raised to first: 0 spreads growth evenly, and a value above 1 gathers it on the best ground
without changing how much grows. Pellets that would fall inside a rock are dropped. Eating
removes pellets by index.

Determinism: every draw comes from the ``resources`` generator.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.environment.terrain import FERTILITY, Terrain
from app.simulation.config import ResourceConfig

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]


class FoodField:
    """Growable arrays of pellet positions with logistic, fertility-weighted regeneration."""

    def __init__(self, config: ResourceConfig, terrain: Terrain) -> None:
        self.config = config
        self.x: FloatArray = np.empty(0, dtype=np.float64)
        self.y: FloatArray = np.empty(0, dtype=np.float64)
        self.set_terrain(terrain)

    def set_terrain(self, terrain: Terrain) -> None:
        """Adopt a terrain and work out where food can grow on it."""
        self.terrain = terrain
        # Per-cell spawn weights: fertility, zeroed on cells whose centre sits inside a rock.
        fertility = FERTILITY[terrain.biome].astype(np.float64)
        if self.config.patchiness != 1.0:  # 1 leaves the weights exactly as the biomes give them
            fertility = fertility**self.config.patchiness
        cx = (np.arange(terrain.nx) + 0.5) * terrain.cell
        cy = (np.arange(terrain.ny) + 0.5) * terrain.cell
        gx, gy = np.meshgrid(cx, cy)
        blocked = terrain.blocks(gx.ravel(), gy.ravel()).reshape(terrain.ny, terrain.nx)
        weight = np.where(blocked, 0.0, fertility)
        total = weight.sum()
        self._cell_prob = (weight / total).ravel() if total > 0 else None
        self._cell_centres = (cx, cy)

    @property
    def count(self) -> int:
        return int(self.x.shape[0])

    def seed_initial(self, gen: np.random.Generator) -> None:
        """Place the starting pellets (``initial_food``) at tick 0."""
        self.x = np.empty(0, dtype=np.float64)
        self.y = np.empty(0, dtype=np.float64)
        self._spawn(gen, self.config.initial_food)

    def regenerate(self, gen: np.random.Generator, growth: float = 1.0) -> int:
        """Spawn ``Poisson(growth · regen_rate · (1 − F/K))`` pellets; returns how many."""
        k = self.config.max_food
        deficit = max(0.0, 1.0 - self.count / k)
        lam = growth * self.config.regen_rate * deficit
        if lam <= 0.0:
            return 0
        n = int(gen.poisson(lam))
        n = min(n, k - self.count)
        return self._spawn(gen, n) if n > 0 else 0

    def _spawn(self, gen: np.random.Generator, n: int) -> int:
        if n <= 0 or self._cell_prob is None:
            return 0
        cx, cy = self._cell_centres
        cell = gen.choice(self._cell_prob.size, size=n, p=self._cell_prob)
        row = cell // self.terrain.nx
        col = cell % self.terrain.nx
        half = self.terrain.cell / 2
        px = cx[col] + gen.uniform(-half, half, n)
        py = cy[row] + gen.uniform(-half, half, n)
        px = np.clip(px, 0, self.terrain.geometry.width)
        py = np.clip(py, 0, self.terrain.geometry.height)
        keep = ~self.terrain.blocks(px, py, self.config.food_radius)
        px, py = px[keep], py[keep]
        self.x = np.concatenate([self.x, px])
        self.y = np.concatenate([self.y, py])
        return int(px.shape[0])

    def remove(self, eaten: IntArray | NDArray[np.bool_]) -> None:
        """Remove pellets by integer index or boolean mask."""
        eaten = np.asarray(eaten)
        if eaten.dtype == bool:
            mask = ~eaten
        else:
            mask = np.ones(self.count, dtype=bool)
            mask[eaten] = False
        self.x = self.x[mask]
        self.y = self.y[mask]
