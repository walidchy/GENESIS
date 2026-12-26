"""Population metrics sampled from the live state.

Each sample summarizes the population without touching it: counts, mean energy, age and
generation, and three diversity measures that distinguish a converged population from a varied
one — the mean per-gene variance, the mean pairwise genetic distance over a random sub-sample
(sampling keeps it affordable for large populations), and the number of distinct founding
lineages still alive. Birth and death tallies are kept by the engine and merged in when a
sample is recorded.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.genetics.genome import GENE_NAMES
from app.organisms.population import Population

FloatArray = NDArray[np.float64]

# The inherited traits whose population means are sampled over time. ``lifespan`` here is the
# inherited maximum age, which is not how long organisms actually live (``mean_age_at_death``).
KEY_TRAITS = (
    "size",
    "max_speed",
    "sensor_range",
    "metabolic_efficiency",
    "lifespan",
    "thermal_tolerance",
    "carnivory",
)


def mean_pairwise_distance(genes: FloatArray, gen: np.random.Generator, sample_size: int) -> float:
    """Mean Euclidean distance between genomes over a random sub-sample (0 if fewer than two)."""
    n = genes.shape[0]
    if n < 2:
        return 0.0
    if n > sample_size:
        pick = gen.choice(n, size=sample_size, replace=False)
        genes = genes[pick]
    diff = genes[:, None, :] - genes[None, :, :]
    dist = np.sqrt((diff * diff).sum(axis=-1))
    upper = np.triu_indices(genes.shape[0], k=1)
    return float(dist[upper].mean())


def sample(
    pop: Population,
    food_count: int,
    tick: int,
    gen: np.random.Generator,
    energy_capacity: float,
    diversity_sample_size: int,
) -> dict:
    """A population-derived metrics record (birth/death counters are added by the engine)."""
    n = len(pop)
    if n == 0:
        return {
            "tick": tick,
            "population": 0,
            "food": int(food_count),
            "mean_energy": 0.0,
            "mean_age": 0.0,
            "mean_generation": 0.0,
            "max_generation": 0,
            "lineages": 0,
            "gene_variance": 0.0,
            "mean_pairwise_distance": 0.0,
            "trait_means": dict.fromkeys(KEY_TRAITS, 0.0),
        }
    capacity = pop.capacity(energy_capacity)
    return {
        "tick": tick,
        "population": n,
        "food": int(food_count),
        "mean_energy": float(np.mean(pop.energy / np.maximum(capacity, 1e-9))),
        "mean_age": float(np.mean(pop.age)),
        "mean_generation": float(np.mean(pop.generation)),
        "max_generation": int(np.max(pop.generation)),
        "lineages": int(np.unique(pop.lineage).size),
        "gene_variance": float(np.mean(np.var(pop.genes, axis=0))),
        "mean_pairwise_distance": mean_pairwise_distance(pop.genes, gen, diversity_sample_size),
        "trait_means": {name: float(np.mean(pop.phenotype[name])) for name in KEY_TRAITS},
    }


assert set(KEY_TRAITS).issubset(GENE_NAMES)
