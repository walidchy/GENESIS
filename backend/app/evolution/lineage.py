"""The ancestry record: who descended from whom, and how each life ended.

The population only holds the living. This registry keeps one compact row for *every* organism
that ever existed, so ancestry can be followed after death. Ids are allocated in order and
never reused, which makes the id itself the row number: every lookup is O(1).

Memory: 40 bytes per organism ever born, in arrays that double when full (amortized O(1) per
birth), so a million births take about 40 MB.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.organisms.population import Population

IntArray = NDArray[np.int64]

ALIVE = -1

_COLUMNS: dict[str, type] = {
    "parent": np.int64,  # id, or −1 for a founder
    "founder": np.int64,  # id of the root of this organism's line
    "birth": np.int32,
    "death": np.int32,  # tick, or ALIVE
    "generation": np.int32,
    "species": np.int32,  # species at birth
    "children": np.int32,
    "cause": np.int8,  # index into DEATH_CAUSES, or ALIVE
}


class LineageRegistry:
    """Growable columns indexed by organism id."""

    def __init__(self) -> None:
        self.count = 0
        self._data = {name: np.zeros(256, dtype=dtype) for name, dtype in _COLUMNS.items()}

    def column(self, name: str) -> np.ndarray:
        """The used part of one column (a view: do not modify)."""
        return self._data[name][: self.count]

    def record_births(self, pop: Population) -> None:
        """Add every organism in the population that has no row yet (its newest members)."""
        new = np.flatnonzero(pop.id >= self.count)
        if new.size == 0:
            return
        ids = pop.id[new]
        self._reserve(int(ids[-1]) + 1)
        data = self._data
        data["parent"][ids] = pop.parent[new]
        data["founder"][ids] = pop.lineage[new]
        data["birth"][ids] = pop.birth_tick[new]
        data["death"][ids] = ALIVE
        data["generation"][ids] = pop.generation[new]
        data["species"][ids] = pop.species[new]
        data["children"][ids] = 0
        data["cause"][ids] = ALIVE
        parents = pop.parent[new]
        np.add.at(data["children"], parents[parents >= 0], 1)
        self.count = int(ids[-1]) + 1

    def record_deaths(self, ids: IntArray, tick: int, cause: IntArray) -> None:
        self._data["death"][ids] = tick
        self._data["cause"][ids] = cause

    def ancestors(self, organism_id: int, limit: int = 64) -> list[int]:
        """Ids from the parent back towards the founder, nearest first. O(generations)."""
        chain: list[int] = []
        parent = self._data["parent"]
        current = int(parent[organism_id])
        while current >= 0 and len(chain) < limit:
            chain.append(current)
            current = int(parent[current])
        return chain

    def children_of(self, organism_id: int) -> IntArray:
        return np.flatnonzero(self.column("parent") == organism_id)

    def describe(self, organism_id: int) -> dict[str, int]:
        """One organism's row as plain integers."""
        if not 0 <= organism_id < self.count:
            raise KeyError(organism_id)
        return {name: int(self._data[name][organism_id]) for name in _COLUMNS}

    # -- persistence --------------------------------------------------------
    def state(self) -> dict[str, np.ndarray]:
        return {name: self.column(name).copy() for name in _COLUMNS}

    def restore(self, state: dict[str, np.ndarray]) -> None:
        self.count = int(state["parent"].shape[0])
        self._data = {name: np.array(state[name], dtype=dt) for name, dt in _COLUMNS.items()}

    def _reserve(self, rows: int) -> None:
        size = self._data["parent"].shape[0]
        if rows <= size:
            return
        grown = max(rows, 2 * size, 256)
        for name, column in self._data.items():
            bigger = np.zeros(grown, dtype=column.dtype)
            bigger[: self.count] = column[: self.count]
            self._data[name] = bigger
