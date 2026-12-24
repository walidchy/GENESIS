"""Population metrics: counts, diversity measures and the empty-population case."""

from __future__ import annotations

import numpy as np

from app.analytics.metrics import KEY_TRAITS, mean_pairwise_distance, sample
from app.genetics.genome import found
from app.organisms.population import Population
from app.simulation.config import FounderTraits
from app.simulation.rng import RandomStreams


def _pop(n: int, spread: float = 0.1) -> Population:
    genes = found(RandomStreams(1)["founders"], n, FounderTraits(), spread)
    z = np.zeros(n)
    return Population.initial(genes, z + 500, z + 500, z, z + 50)


def test_empty_population_is_all_zeros() -> None:
    record = sample(
        Population(),
        food_count=12,
        tick=5,
        gen=RandomStreams(1)["analytics"],
        energy_capacity=100.0,
        diversity_sample_size=64,
    )
    assert record["population"] == 0
    assert record["food"] == 12
    assert record["lineages"] == 0
    assert record["trait_means"]["size"] == 0.0


def test_sample_reports_population_and_lineages() -> None:
    pop = _pop(40)
    record = sample(pop, 100, 3, RandomStreams(1)["analytics"], 100.0, 64)
    assert record["population"] == 40
    assert record["lineages"] == 40  # every founder is its own lineage
    assert record["max_generation"] == 0
    assert set(record["trait_means"]) == set(KEY_TRAITS)
    assert 0.0 <= record["mean_energy"] <= 1.0


def test_identical_genomes_have_zero_diversity() -> None:
    pop = _pop(30, spread=0.0)  # founders share the template exactly
    record = sample(pop, 0, 0, RandomStreams(1)["analytics"], 100.0, 64)
    assert np.isclose(record["gene_variance"], 0.0)
    assert np.isclose(record["mean_pairwise_distance"], 0.0)


def test_varied_genomes_have_positive_diversity() -> None:
    varied = _pop(60, spread=0.2)
    assert mean_pairwise_distance(varied.genes, RandomStreams(1)["analytics"], 64) > 0.0


def test_pairwise_sampling_is_deterministic() -> None:
    pop = _pop(500, spread=0.15)
    a = mean_pairwise_distance(pop.genes, RandomStreams(2)["analytics"], 64)
    b = mean_pairwise_distance(pop.genes, RandomStreams(2)["analytics"], 64)
    assert a == b
