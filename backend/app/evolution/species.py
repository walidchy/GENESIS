"""Simulated species: genetic clusters followed through time as a branching tree.

Reproduction here is asexual, so the biological species concept (who can breed with whom) does
not apply. A "simulated species" is a cluster of similar genomes, found by leader clustering
with a fixed threshold. It is a tool for describing divergence, not a claim about biology.

Every ``interval`` ticks:

1. each species' centroid becomes the mean genome of its living members,
2. members farther than ``threshold`` from their centroid are *strays*,
3. a stray joins the nearest existing species within the threshold, otherwise strays that lie
   within the threshold of one another found a new species, whose parent is the one they left.

A new species needs ``min_members`` strays, so one odd mutant never counts as speciation. The
neutral ``pigment`` gene is ignored. Offspring inherit their parent's species until the next
update. No randomness is involved: strays are processed in id order.

Complexity per update: O(N·G) for centroids plus O(S·K·G) for S strays against K species.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
from numpy.typing import NDArray

from app.genetics.genome import GENE_COUNT, gene_index
from app.organisms.population import Population
from app.simulation.config import SpeciesConfig

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

_COMPARED = np.array([i for i in range(GENE_COUNT) if i != gene_index("pigment")])

_ONSET = ("Lum", "Aby", "Noc", "Vel", "Tha", "Cor", "Myr", "Sel", "Pha", "Rho", "Zeph", "Ond")
_STEM = ("ino", "ari", "oxi", "ela", "uvi", "ora", "ethi", "ymo", "asi", "ophi", "umbri", "idi")
_ENDING = ("ra", "dis", "ta", "nax", "lia", "phora", "crea", "mys", "vaga", "stra")
_EPITHET = (
    "tenuis", "velox", "ignota", "serena", "profunda", "errans", "vorax", "minuta", "lucens",
    "robusta", "gracilis", "prima", "fugax", "tarda", "nivalis", "arida", "socialis", "mutata",
)  # fmt: skip


def species_name(species_id: int) -> str:
    """A pronounceable invented binomial, fixed by the id (co-prime strides avoid repeats)."""
    n = species_id
    genus = _ONSET[(n * 5) % 12] + _STEM[(n * 7 + n // 12) % 12] + _ENDING[(n * 3 + n // 5) % 10]
    return f"{genus} {_EPITHET[(n * 11 + n // 18) % 18]}"


@dataclass
class Species:
    id: int
    parent: int  # −1 for a founding species
    born: int
    centroid: list[float]
    extinct: int | None = None
    peak: int = 0
    population: int = 0
    # (tick, members) at each update; thinned by half whenever it outgrows HISTORY_LIMIT.
    history: list[tuple[int, int]] = field(default_factory=list)

    @property
    def name(self) -> str:
        return species_name(self.id)


HISTORY_LIMIT = 240


class SpeciesTracker:
    """All species that ever existed in one run, with updates driven by the engine."""

    def __init__(self, cfg: SpeciesConfig) -> None:
        self.cfg = cfg
        self.species: list[Species] = []

    @property
    def living(self) -> list[Species]:
        return [s for s in self.species if s.extinct is None]

    def update(self, pop: Population, tick: int) -> None:
        """Reassign strays, open and close species. Writes ``pop.species``."""
        genes = pop.genes[:, _COMPARED]
        if len(pop):
            self._refresh_centroids(pop.species, genes)
            strays = np.flatnonzero(self._distance_to_own(pop.species, genes) > self.cfg.threshold)
            self._place(pop, genes, strays, tick)
        counts = np.bincount(pop.species[pop.species >= 0], minlength=len(self.species))
        for species in self.living:
            members = int(counts[species.id])
            species.population = members
            species.peak = max(species.peak, members)
            species.history.append((tick, members))
            if len(species.history) > HISTORY_LIMIT:
                species.history = species.history[::2]
            if members == 0:
                species.extinct = tick

    # -- steps --------------------------------------------------------------
    def _refresh_centroids(self, assigned: IntArray, genes: FloatArray) -> None:
        member = assigned >= 0
        size = np.bincount(assigned[member], minlength=len(self.species))
        total = np.zeros((len(self.species), genes.shape[1]))
        np.add.at(total, assigned[member], genes[member])
        for species in self.living:
            if size[species.id]:
                species.centroid = (total[species.id] / size[species.id]).tolist()

    def _distance_to_own(self, assigned: IntArray, genes: FloatArray) -> FloatArray:
        """Distance to the assigned centroid; infinite for organisms without a species yet."""
        distance = np.full(genes.shape[0], np.inf)
        member = assigned >= 0
        if member.any():
            centroids = np.array([s.centroid for s in self.species])
            distance[member] = np.linalg.norm(genes[member] - centroids[assigned[member]], axis=1)
        return distance

    def _place(self, pop: Population, genes: FloatArray, strays: IntArray, tick: int) -> None:
        if strays.size == 0:
            return
        living = self.living
        if living:
            centroids = np.array([s.centroid for s in living])
            ids = np.array([s.id for s in living])
            distance = np.linalg.norm(genes[strays][:, None, :] - centroids[None], axis=2)
            nearest = distance.argmin(axis=1)
            joins = distance[np.arange(strays.size), nearest] <= self.cfg.threshold
            pop.species[strays[joins]] = ids[nearest[joins]]
            strays = strays[~joins]
        while strays.size:
            leader = genes[strays[0]]
            close = np.linalg.norm(genes[strays] - leader, axis=1) <= self.cfg.threshold
            group, strays = strays[close], strays[~close]
            homeless = pop.species[group] < 0
            if group.size >= self.cfg.min_members or homeless.any():
                origins = pop.species[group[~homeless]]
                parent = int(np.bincount(origins).argmax()) if origins.size else -1
                self._open(pop, genes, group, parent, tick)

    def _open(
        self, pop: Population, genes: FloatArray, group: IntArray, parent: int, tick: int
    ) -> None:
        new = Species(len(self.species), parent, tick, genes[group].mean(axis=0).tolist())
        self.species.append(new)
        pop.species[group] = new.id

    # -- persistence --------------------------------------------------------
    def state(self) -> list[dict]:
        return [asdict(s) for s in self.species]

    def restore(self, state: list[dict]) -> None:
        self.species = [
            Species(**{**s, "history": [tuple(point) for point in s["history"]]}) for s in state
        ]
