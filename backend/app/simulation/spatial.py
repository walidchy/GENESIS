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

    ``SpatialHashGrid.query`` already returns pairs grouped by query, so the minimum of each
    group is one ``minimum.reduceat`` pass — O(P). Ungrouped input is first grouped by a stable
    sort — O(P log P).
    """
    result = np.full(n_queries, -1, dtype=np.int64)
    if query.size == 0:
        return result
    order = None
    if np.any(query[1:] < query[:-1]):
        order = np.argsort(query, kind="stable")
        query, key = query[order], key[order]
    starts = np.flatnonzero(np.concatenate(([True], query[1:] != query[:-1])))
    lengths = np.diff(np.append(starts, query.size))
    smallest = np.repeat(np.minimum.reduceat(key, starts), lengths)
    hits = np.flatnonzero(key == smallest)
    hit_query = query[hits]
    first = np.concatenate(([True], hit_query[1:] != hit_query[:-1]))
    picked = hits[first]
    result[hit_query[first]] = picked if order is None else order[picked]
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


@dataclass(frozen=True)
class Nearest:
    """The nearest point per query. ``index`` is ``-1`` (and ``dist`` ``inf``) where none is."""

    index: IntArray
    dx: FloatArray
    dy: FloatArray
    dist: FloatArray

    @property
    def found(self) -> NDArray[np.bool_]:
        return self.index >= 0


class NeighbourIndex:
    """Exact nearest-neighbour search by growing the search disc.

    Collecting *every* pair within a sensing radius only to keep the closest wastes most of the
    work in a crowded world. Here the first round searches a small disc whose radius follows the
    point density (``√(area / P)``, about three points per disc if they are spread evenly). A
    query that finds a point is finished: anything outside the disc is farther away. Only the
    unresolved queries move on to a disc :data:`GROWTH` times larger, until each reaches its own
    radius. Every round uses a grid whose cells match its disc.

    Complexity: O(P log P) per round to build, and O(Q) candidates in the crowded case instead
    of O(Q · neighbours in range). Worst case (all points in one spot) is still O(Q · P).
    """

    GROWTH = 2.5
    MIN_DISC = 6.0

    def __init__(self, geometry: Geometry, x: FloatArray, y: FloatArray) -> None:
        self.geometry = geometry
        self.x = np.asarray(x, dtype=np.float64)
        self.y = np.asarray(y, dtype=np.float64)
        area = geometry.width * geometry.height
        self._disc = max(self.MIN_DISC, float(np.sqrt(area / max(1, self.x.size))))
        self._grids: dict[int, SpatialHashGrid] = {}

    def _grid(self, level: int) -> SpatialHashGrid:
        grid = self._grids.get(level)
        if grid is None:
            grid = SpatialHashGrid(self.geometry, self._disc * self.GROWTH**level)
            grid.build(self.x, self.y)
            self._grids[level] = grid
        return grid

    def nearest(
        self,
        qx: FloatArray,
        qy: FloatArray,
        radius: FloatArray | float,
        exclude: IntArray | None = None,
    ) -> Nearest:
        """Closest point within each query's radius. ``exclude[i]`` is ignored by query ``i``."""
        qx = np.asarray(qx, dtype=np.float64)
        qy = np.asarray(qy, dtype=np.float64)
        n = qx.shape[0]
        index = np.full(n, -1, dtype=np.int64)
        dx, dy, dist = np.zeros(n), np.zeros(n), np.full(n, np.inf)
        if n == 0 or self.x.size == 0:
            return Nearest(index, dx, dy, dist)
        reach = np.broadcast_to(np.asarray(radius, dtype=np.float64), qx.shape)
        todo = np.arange(n, dtype=np.int64)
        level = 0
        while todo.size:
            disc = self._disc * self.GROWTH**level
            pairs = self._grid(level).query(
                qx[todo],
                qy[todo],
                np.minimum(reach[todo], disc),
                None if exclude is None else exclude[todo],
            )
            pick = first_per_query(pairs.query, pairs.dist, todo.size)
            hit = pick >= 0
            rows, who = pick[hit], todo[hit]
            index[who] = pairs.point[rows]
            dx[who], dy[who], dist[who] = pairs.dx[rows], pairs.dy[rows], pairs.dist[rows]
            todo = todo[~hit & (reach[todo] > disc)]
            level += 1
        return Nearest(index, dx, dy, dist)
