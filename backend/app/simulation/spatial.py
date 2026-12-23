"""Vectorized uniform spatial hash grid.

Problem
-------
Each tick every organism needs the food pellets and organisms within its sensing radius.
Comparing every query point with every data point costs O(Q · P) distance evaluations.

Idea
----
Cover the world with square cells whose side is close to the largest query radius. A point
within distance *r* of a query can only lie in the query's own cell or in the cells at most
``k = ceil(r / cell)`` cells away. Only those candidates are tested.

Layout (compressed sparse rows)
-------------------------------
``build`` computes each point's cell id, sorts point indices by cell (``order``) and stores,
per cell, where its run starts in ``order`` (``starts``) and how long it is (``counts``):

    cell:    0    1        2   3 ...
    order:  [7] [2, 9, 4]  []  [1, 5]
    starts:  0    1        4   4
    counts:  1    3        0   2

Query without Python loops
--------------------------
For Q queries and K neighbour cells we have Q·K (query, cell) pairs, each with ``counts[cell]``
candidates. ``np.repeat`` expands every pair into one row per candidate ("ragged expansion"),
and ``arange(total) − repeat(row_offsets)`` gives each row's position inside its cell's run.
Distances are then evaluated for all candidates at once and filtered by each query's radius.

Complexity: build O(P log P) (sort); query O(Q·K + C) where C is the number of candidates.
Worst case (all points in one cell) degrades to O(Q · P).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from app.simulation.geometry import Geometry

IntArray = NDArray[np.int64]
FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class Pairs:
    """Query/point pairs within range. All arrays have the same length."""

    query: IntArray
    point: IntArray
    dx: FloatArray  # displacement from query to point (shortest under wrap)
    dy: FloatArray
    dist: FloatArray

    def __len__(self) -> int:
        return int(self.query.shape[0])

    def subset(self, mask: NDArray[np.bool_]) -> Pairs:
        return Pairs(
            self.query[mask], self.point[mask], self.dx[mask], self.dy[mask], self.dist[mask]
        )


def first_per_query(query: IntArray, key: FloatArray, n_queries: int) -> IntArray:
    """Index (into the pair arrays) of the pair with the smallest ``key`` for each query.

    Returns an array of length ``n_queries`` holding ``-1`` for queries without pairs.
    Ties are broken by the original pair order, which is deterministic.
    """
    result = np.full(n_queries, -1, dtype=np.int64)
    if query.size == 0:
        return result
    order = np.lexsort((key, query))  # primary: query, secondary: key
    q_sorted = query[order]
    is_first = np.empty(q_sorted.shape, dtype=bool)
    is_first[0] = True
    is_first[1:] = q_sorted[1:] != q_sorted[:-1]
    result[q_sorted[is_first]] = order[is_first]
    return result


class SpatialHashGrid:
    """Uniform grid over a rectangular world, rebuilt whenever the points move."""

    def __init__(self, geometry: Geometry, cell_size: float) -> None:
        if cell_size <= 0:
            raise ValueError("cell_size must be positive")
        self.geometry = geometry
        # At least 3 cells per axis so that a 3×3 neighbourhood never visits a cell twice.
        self.nx = max(3, int(geometry.width // cell_size))
        self.ny = max(3, int(geometry.height // cell_size))
        self.cell_w = geometry.width / self.nx
        self.cell_h = geometry.height / self.ny
        self.n_cells = self.nx * self.ny
        self.x: FloatArray = np.empty(0)
        self.y: FloatArray = np.empty(0)
        self.order: IntArray = np.empty(0, dtype=np.int64)
        self.starts: IntArray = np.zeros(self.n_cells, dtype=np.int64)
        self.counts: IntArray = np.zeros(self.n_cells, dtype=np.int64)

    def _cell_coords(self, x: FloatArray, y: FloatArray) -> tuple[IntArray, IntArray]:
        cx = np.clip((x / self.cell_w).astype(np.int64), 0, self.nx - 1)
        cy = np.clip((y / self.cell_h).astype(np.int64), 0, self.ny - 1)
        return cx, cy

    def build(self, x: FloatArray, y: FloatArray) -> None:
        """Index points. O(P log P)."""
        self.x = np.asarray(x, dtype=np.float64)
        self.y = np.asarray(y, dtype=np.float64)
        cx, cy = self._cell_coords(self.x, self.y)
        cell = cy * self.nx + cx
        self.order = np.argsort(cell, kind="stable").astype(np.int64)
        self.counts = np.bincount(cell, minlength=self.n_cells).astype(np.int64)
        self.starts = np.cumsum(self.counts) - self.counts

    def _offsets(self, reach: int, n: int) -> IntArray:
        if self.geometry.wrap and 2 * reach + 1 >= n:
            return np.arange(n, dtype=np.int64) - n // 2  # every column/row exactly once
        return np.arange(-reach, reach + 1, dtype=np.int64)

    def query(
        self,
        qx: FloatArray,
        qy: FloatArray,
        radius: FloatArray | float,
        exclude: IntArray | None = None,
    ) -> Pairs:
        """All (query, point) pairs with distance ≤ the query's radius.

        ``exclude[i]`` (optional) is a point index that query ``i`` must ignore — used to skip
        an organism's own entry when organisms query organisms.
        """
        qx = np.asarray(qx, dtype=np.float64)
        qy = np.asarray(qy, dtype=np.float64)
        n_q = qx.shape[0]
        radius_arr = np.broadcast_to(np.asarray(radius, dtype=np.float64), qx.shape)
        empty = Pairs(
            np.empty(0, np.int64), np.empty(0, np.int64), np.empty(0), np.empty(0), np.empty(0)
        )
        if n_q == 0 or self.x.size == 0:
            return empty

        r_max = float(radius_arr.max())
        off_x = self._offsets(int(np.ceil(r_max / self.cell_w)), self.nx)
        off_y = self._offsets(int(np.ceil(r_max / self.cell_h)), self.ny)
        qcx, qcy = self._cell_coords(qx, qy)

        # (Q, Kx·Ky) neighbour cell coordinates
        cx = (qcx[:, None, None] + off_x[None, None, :]).repeat(off_y.size, axis=1)
        cy = (qcy[:, None, None] + off_y[None, :, None]).repeat(off_x.size, axis=2)
        cx = cx.reshape(n_q, -1)
        cy = cy.reshape(n_q, -1)
        if self.geometry.wrap:
            cx %= self.nx
            cy %= self.ny
            valid = np.ones(cx.shape, dtype=bool)
        else:
            valid = (cx >= 0) & (cx < self.nx) & (cy >= 0) & (cy < self.ny)

        cell = np.where(valid, cy * self.nx + cx, 0).ravel()
        n = np.where(valid.ravel(), self.counts[cell], 0)
        total = int(n.sum())
        if total == 0:
            return empty

        q_idx = np.repeat(np.repeat(np.arange(n_q, dtype=np.int64), cx.shape[1]), n)
        run_start = np.repeat(self.starts[cell], n)
        row_offset = np.repeat(np.cumsum(n) - n, n)
        p_idx = self.order[run_start + (np.arange(total, dtype=np.int64) - row_offset)]

        dx, dy = self.geometry.delta(qx[q_idx], qy[q_idx], self.x[p_idx], self.y[p_idx])
        d2 = dx * dx + dy * dy
        keep = d2 <= radius_arr[q_idx] ** 2
        if exclude is not None:
            keep &= p_idx != np.asarray(exclude)[q_idx]
        return Pairs(q_idx[keep], p_idx[keep], dx[keep], dy[keep], np.sqrt(d2[keep]))
