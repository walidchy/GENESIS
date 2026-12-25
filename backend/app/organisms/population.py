"""The population as a structure of arrays.

Every live organism is one column across a set of parallel NumPy arrays — position, energy,
genome, and so on — instead of a Python object. A tick then touches the whole population with
a few vectorized operations. Birth appends columns; death keeps a boolean-masked subset.

Each organism carries a stable integer ``id`` (never reused) so that lineages can be followed
after death, plus its ``generation`` and ``parent`` id. What an organism *inherits* is in
``genes`` and ``weights``; what it *acquires* during life is in ``acquired`` and is never
handed to its offspring. Phenotype arrays (size, speed, …) are
cached expressions of the genome and recomputed whenever the genome set changes, keeping the
genome the single source of truth.

Energy capacity scales with size² (bigger bodies store more); the body radius scales with size.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.genetics.genome import GENE_COUNT, express

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

BASE_RADIUS = 3.0  # body radius (u) of a size-1 organism

# Per-organism scalar state carried through birth and death.
POPULATION_FIELDS: tuple[str, ...] = (
    "id",
    "lineage",
    "generation",
    "parent",
    "species",
    "birth_tick",
    "x",
    "y",
    "heading",
    "speed",
    "energy",
    "health",
    "age",
    "handling",
    "repro_timer",
)
_INT_FIELDS = frozenset({"id", "lineage", "generation", "parent", "species", "birth_tick"})


class Population:
    """Live organisms as parallel arrays, with cached phenotype expression."""

    def __init__(self) -> None:
        for name in POPULATION_FIELDS:
            setattr(self, name, np.empty(0, dtype=np.int64 if name in _INT_FIELDS else np.float64))
        self.genes: FloatArray = np.empty((0, GENE_COUNT), dtype=np.float64)
        self.weights: FloatArray = np.empty((0, 0), dtype=np.float64)
        # What organisms gain during life (learned values, memories). First axis: the organism.
        # Never copied to offspring: a newborn's rows start at zero and its owner module fills
        # them in. This is the line between what is inherited and what is acquired.
        self.acquired: dict[str, np.ndarray] = {}
        self.phenotype: dict[str, FloatArray] = {}
        self.next_id = 0
        self.refresh_phenotype()

    def __len__(self) -> int:
        return int(self.id.shape[0])

    # -- derived quantities -------------------------------------------------
    @property
    def size(self) -> FloatArray:
        return self.phenotype["size"]

    @property
    def radius(self) -> FloatArray:
        return BASE_RADIUS * self.size

    def capacity(self, energy_capacity: float) -> FloatArray:
        return energy_capacity * self.size**2

    def refresh_phenotype(self) -> None:
        self.phenotype = express(self.genes)

    # -- identity -----------------------------------------------------------
    def allocate_ids(self, n: int) -> IntArray:
        ids = np.arange(self.next_id, self.next_id + n, dtype=np.int64)
        self.next_id += n
        return ids

    # -- growth and culling -------------------------------------------------
    def keep(self, mask: NDArray[np.bool_]) -> None:
        """Retain only organisms where ``mask`` is true (death removes the rest)."""
        mask = np.asarray(mask, dtype=bool)
        for name in POPULATION_FIELDS:
            setattr(self, name, getattr(self, name)[mask])
        self.genes = self.genes[mask]
        self.weights = self.weights[mask]
        for name, array in self.acquired.items():
            self.acquired[name] = array[mask]
        self.refresh_phenotype()

    def append(
        self, columns: dict[str, np.ndarray], genes: FloatArray, weights: FloatArray
    ) -> None:
        """Add offspring columns to every array and refresh the phenotype."""
        for name in POPULATION_FIELDS:
            setattr(self, name, np.concatenate([getattr(self, name), np.asarray(columns[name])]))
        self.genes = np.concatenate([self.genes, np.asarray(genes, dtype=np.float64)])
        self.weights = np.concatenate([self.weights, np.asarray(weights, dtype=np.float64)])
        added = len(self) - next(iter(self.acquired.values())).shape[0] if self.acquired else 0
        for name, array in self.acquired.items():
            blank = np.zeros((added, *array.shape[1:]), dtype=array.dtype)
            self.acquired[name] = np.concatenate([array, blank])
        self.refresh_phenotype()

    def immigrate(
        self,
        genes: FloatArray,
        x: FloatArray,
        y: FloatArray,
        heading: FloatArray,
        weights: FloatArray | None,
        tick: int,
    ) -> None:
        """Add unrelated founders to a living population: new ids, new lineages, generation 0."""
        n = int(np.asarray(x).shape[0])
        arrivals = Population.initial(genes, x, y, heading, np.zeros(n), weights)
        ids = self.allocate_ids(n)
        columns = {name: getattr(arrivals, name) for name in POPULATION_FIELDS}
        columns |= {"id": ids, "lineage": ids, "birth_tick": np.full(n, tick, dtype=np.int64)}
        self.append(columns, arrivals.genes, arrivals.weights)

    @classmethod
    def initial(
        cls,
        genes: FloatArray,
        x: FloatArray,
        y: FloatArray,
        heading: FloatArray,
        energy: FloatArray,
        weights: FloatArray | None = None,
    ) -> Population:
        """Assemble a founding population from placed genes: generation 0, full health, age 0.

        The engine supplies positions (placed off obstacles) and founder energy; this builds the
        rest of the state and allocates the first block of ids.
        """
        pop = cls()
        n = int(np.asarray(x).shape[0])
        pop.genes = np.asarray(genes, dtype=np.float64).reshape(n, GENE_COUNT)
        pop.weights = (
            np.empty((n, 0), dtype=np.float64)
            if weights is None
            else np.asarray(weights, dtype=np.float64).reshape(n, -1)
        )
        pop.id = pop.allocate_ids(n)
        pop.lineage = pop.id.copy()  # founders are their own lineage root
        pop.generation = np.zeros(n, dtype=np.int64)
        pop.parent = np.full(n, -1, dtype=np.int64)
        pop.species = np.full(n, -1, dtype=np.int64)  # assigned by the species tracker
        pop.birth_tick = np.zeros(n, dtype=np.int64)
        pop.x = np.asarray(x, dtype=np.float64)
        pop.y = np.asarray(y, dtype=np.float64)
        pop.heading = np.asarray(heading, dtype=np.float64)
        pop.speed = np.zeros(n, dtype=np.float64)
        pop.energy = np.asarray(energy, dtype=np.float64)
        pop.health = np.ones(n, dtype=np.float64)
        pop.age = np.zeros(n, dtype=np.float64)
        pop.handling = np.zeros(n, dtype=np.float64)
        pop.repro_timer = np.zeros(n, dtype=np.float64)
        pop.refresh_phenotype()
        return pop
